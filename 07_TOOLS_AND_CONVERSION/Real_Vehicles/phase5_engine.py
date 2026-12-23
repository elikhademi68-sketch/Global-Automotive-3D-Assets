#!/usr/bin/env python3
"""Phase 5 engine: continued multi-source discovery and real-vehicle GLB acquisition.

Builds on the Phase 4 engine: the verified bulk libraries are checked again
(candidates already acquired are not re-downloaded), the Khronos glTF-Sample-Assets
vehicle samples are read with their own model README licence evidence (generic
assets only, never counted as real production vehicles), and a wider dynamic GitHub
search runs with new queries. Everything downloaded is converted, validated,
deduplicated against every preserved record and recorded with its real geometric and
mesh-structure evidence. No incomplete model is ever marked Complete and X-Ray Ready
stays false.
"""
from __future__ import annotations

import copy
import hashlib
import html
import json
import re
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
import phase4_engine as p4  # noqa: E402

GLOBAL = ROOT / "GLOBAL_VEHICLE_ASSETS"
MANIFESTS = GLOBAL / "MANIFESTS"
REPORTS = GLOBAL / "REPORTS"
THUMBNAILS = GLOBAL / "THUMBNAILS" / "phase5"
DEFAULT_RELEASE_TAG = "global-vehicle-glb-v5"
PHASE5_ORIGIN = "global_completion_phase5"
WORK_BRANCH = "workstream/obd-ai-diagnostics-prep"
RAW_BRANCH_PREFIX = f"https://raw.githubusercontent.com/{v1.OWN_REPO}/{WORK_BRANCH}/"
ORIGINAL_BUILD_INDEX = p3.build_global_index_v3
ORIGINAL_P4_BUILD_INDEX = p4.build_index
ORIGINAL_P4_MAKE_RECORD = p4.make_record

KHRONOS_REPO = "KhronosGroup/glTF-Sample-Assets"
KHRONOS_BRANCH = "main"
KHRONOS_RAW = f"https://raw.githubusercontent.com/{KHRONOS_REPO}/{KHRONOS_BRANCH}/"
# Khronos glTF-Sample-Assets vehicle models (sample assets, so generic, never real).
# Verified in the repository: Models/<model>/glTF-Binary/<model>.glb exists for each.
KHRONOS_MODELS = ["CesiumMilkTruck", "CarConcept", "ToyCar"]

# New Phase 5 search terms (not the Phase 4 query list): wider dynamic discovery.
PHASE5_QUERIES = [
    "3d car models free", "car 3d models collection", "race car 3d model", "classic car 3d model",
    "sports car 3d model", "muscle car 3d model", "concept car 3d model", "low poly car pack",
    "car model pack glb", "automotive 3d models", "car 3d assets download", "vehicle 3d assets free",
    "real car 3d model", "suv 3d model glb", "sedan 3d model glb", "coupe 3d model glb",
    "hatchback 3d model glb", "pickup 3d model glb", "truck 3d model glb", "van 3d model glb",
    "car collection 3d", "vehicle models obj free", "car models gltf free", "car models obj free",
    "car models stl free", "automotive assets glb", "racing car glb model", "vehicle 3d models free",
]


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _licence_info_for(label: object) -> dict[str, Any]:
    info = v1.global_license_info(label)
    if not info.get("supported"):
        info = eng.unknown_license_info(str(label or "licence not stated"), None)
    return info


def _read_text(url: str, max_bytes: int = 250_000) -> str:
    data, error = base.request_bytes(url, max_bytes=max_bytes, timeout=40, retries=2)
    if error is not None or data is None:
        return ""
    return data.decode("utf-8", "replace")


# --------------------------------------------------------------------------
# Khronos glTF-Sample-Assets generic vehicle samples (licence from model README)
# --------------------------------------------------------------------------
def _khronos_licence(model_readme: str) -> dict[str, Any]:
    """Read the licence the model's own README states (never guessed)."""
    low = model_readme.lower()
    if "cc-by-sa" in low or "cc by-sa" in low or "sharealike" in low or "share alike" in low:
        return _licence_info_for("CC-BY-SA-4.0")
    if "cc-by-4" in low or "cc by 4" in low or "creative commons attribution" in low or "cc-by 4" in low:
        return _licence_info_for("CC-BY-4.0")
    if "creative commons zero" in low or "cc0" in low:
        return _licence_info_for("CC0-1.0")
    if "apache-2" in low or "apache 2" in low or "apache license" in low:
        return _licence_info_for("Apache-2.0")
    if "mit license" in low or "mit licence" in low or "the mit license" in low:
        return _licence_info_for("MIT")
    if "public domain" in low:
        return _licence_info_for("CC0-1.0")
    return eng.unknown_license_info("model README licence not stated", None)


def _khronos_model_glbs(model: str) -> tuple[list[dict[str, Any]], str | None]:
    """Read Models/<model>/glTF-Binary from the GitHub contents API (no full tree)."""
    url = (f"https://api.github.com/repos/{KHRONOS_REPO}/contents/Models/"
           + urllib.parse.quote(model) + "/glTF-Binary")
    data, error = v1.github_json(url)
    if not isinstance(data, list):
        return [], error or "glTF-Binary folder unavailable"
    files: list[dict[str, Any]] = []
    for item in data:
        if not isinstance(item, dict) or item.get("type") != "file":
            continue
        name = str(item.get("name") or "")
        if not name.lower().endswith(".glb"):
            continue
        files.append({"path": str(item.get("path") or f"Models/{model}/glTF-Binary/{name}"),
                      "size": item.get("size")})
    if not files:
        return [], error or "no .glb file listed in the glTF-Binary folder"
    return sorted(files, key=lambda f: str(f["path"])), None


def khronos_sample_candidates(known: dict[str, tuple[str, str | None]],
                               previous: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    existing_keys = {(str(r.get("source_id")), str(r.get("source_candidate_id"))) for r in previous}
    existing_urls = {str(r.get("download_url")) for r in previous if r.get("download_url")}
    meta: dict[str, Any] = {
        "source_id": "github-khronos-gltf-sample-assets", "repo": KHRONOS_REPO,
        "url": f"https://github.com/{KHRONOS_REPO}", "branch": KHRONOS_BRANCH,
        "kind": "github_curated_generic_sample_models", "checked_on": now_iso(),
        "license_status": "from_model_readme", "candidates": 0,
        "license_evidence": ("KhronosGroup/glTF-Sample-Assets: every model folder has its own README.md with the "
                             "model's licence; this run reads Models/<model>/README.md and records only the licence "
                             "it states (CC0, CC BY 4.0, CC BY-SA 4.0, Apache-2.0, MIT), otherwise "
                             "UNKNOWN_OR_UNVERIFIED. The samples are generic assets, never real production vehicles."),
        "http_403_observed": False, "treated_as_missing": False, "errors": [], "candidates_found": 0,
    }
    candidates: list[dict[str, Any]] = []
    for model in KHRONOS_MODELS:
        files, file_error = _khronos_model_glbs(model)
        if not files:
            if file_error:
                meta["errors"].append(f"{model}: {file_error}")
            continue
        path = str(files[0]["path"])
        hint_size = files[0].get("size")
        cid = "khronos-" + base.lower_slug(model)
        key = ("github-khronos-gltf-sample-assets", cid)
        download_url = KHRONOS_RAW + urllib.parse.quote(path, safe="/")
        if key in existing_keys or download_url in existing_urls:
            continue
        readme = _read_text(KHRONOS_RAW + "Models/" + urllib.parse.quote(model) + "/README.md")
        info = _khronos_licence(readme)
        info_lic = _licence_info_for(str(info.get("licence") or "licence not stated")) \
            if info.get("supported") else info
        licence = str(info_lic.get("licence") or "UNKNOWN")
        licence_id = info_lic.get("license_id")
        group = eng.license_group_for(licence_id, licence)
        if group not in eng.STRICT_LICENSE_GROUPS:
            group = "UNKNOWN_OR_UNVERIFIED"
        groups = eng.availability_groups_for(licence, info_lic)
        evidence = (
            "KhronosGroup/glTF-Sample-Assets is the Khronos glTF sample asset repository; "
            f"Models/{model}/README.md was read in this run (licence statement: "
            f"{info_lic.get('license_raw_text') or 'not stated'}; recorded licence {licence}). "
            f"The entry {path} is a sample asset published by the Khronos glTF working group; "
            "it is a generic sample model, never counted as a real production vehicle."
        )
        auth = (
            f"KhronosGroup/glTF-Sample-Assets Models/{model}/README.md and the glTF-Binary file {path} "
            f"identify the '{model}' glTF sample model. It is a sample/generic asset, not a real "
            "production vehicle and no OEM endorsement is claimed."
        )
        candidates.append({
            "source_id": "github-khronos-gltf-sample-assets", "source_repo": KHRONOS_REPO,
            "source_branch": KHRONOS_BRANCH, "source_candidate_id": cid,
            "source_name": model, "brand": "Generic", "model": model,
            "year": None, "generation": None, "variant": None, "country_hint": None,
            "is_real": False, "is_concept": False,
            "source_kind": "github_curated_generic_sample_model", "file_path": path,
            "download_url": download_url, "download_url_fallbacks": [],
            "source_url": f"https://github.com/{KHRONOS_REPO}/blob/{KHRONOS_BRANCH}/{urllib.parse.quote(path, safe='/')}",
            "source_page": f"https://github.com/{KHRONOS_REPO}/tree/{KHRONOS_BRANCH}/Models/{model}",
            "original_source_url": f"https://github.com/{KHRONOS_REPO}",
            "original_source_title": model,
            "author": "Khronos glTF working group",
            "credit": f"KhronosGroup/glTF-Sample-Assets — {model} sample model — {licence}",
            "license_raw": licence, "license_id": licence_id, "license_group": group,
            "licence": licence, "licence_info": info_lic,
            "licence_url": info_lic.get("licence_url"), "licence_evidence": evidence,
            "authenticity_evidence": auth,
            "original_filename": Path(path).name, "thumbnail_url": None,
            "size_hint_bytes": hint_size, "file_exists_in_tree": True,
            "year_basis": "not_stated", "markets": ["global"],
            "source_metadata": {"repository_file": path, "model_readme": f"Models/{model}/README.md"},
            "licence_evidence_date": now_iso()[:10],
        })
    meta["candidates"] = len(candidates)
    meta["candidates_found"] = len(candidates)
    meta["health_status"] = "ok" if candidates else ("degraded" if meta["errors"] else "ok_no_new_candidates")
    return candidates, meta


# --------------------------------------------------------------------------
# Wider dynamic GitHub discovery with the new Phase 5 queries
# --------------------------------------------------------------------------
def dynamic_phase5_candidates(known: dict[str, tuple[str, str | None]], skip_repos: set[str],
                               max_repos: int = 60,
                               max_candidates: int = 36) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    sources: list[dict[str, Any]] = []
    real_candidates: list[dict[str, Any]] = []
    other_candidates: list[dict[str, Any]] = []
    query_log: list[dict[str, Any]] = []
    seen_repos: set[str] = set()
    seen_candidate_ids: set[str] = set()
    known_repo_keys = {str(x).lower() for x in skip_repos if x}
    manual_keys = {r.lower() for r in eng.MANUAL_REPOS}
    for query in PHASE5_QUERIES:
        if len(seen_repos) >= max_repos or len(real_candidates) + len(other_candidates) >= max_candidates:
            break
        url = ("https://api.github.com/search/repositories?q=" + urllib.parse.quote(query)
               + "&per_page=5&sort=stars")
        data, error = v1.github_json(url)
        item_log: dict[str, Any] = {"query": query, "error": error, "repositories": []}
        if error or not isinstance(data, dict):
            query_log.append(item_log)
            continue
        query_repos = 0
        for item in data.get("items") or []:
            if not isinstance(item, dict):
                continue
            full = str(item.get("full_name") or "")
            if not full:
                continue
            low = full.lower()
            if low in seen_repos or low in known_repo_keys or low in manual_keys:
                continue
            if query_repos >= 3:
                break
            seen_repos.add(low)
            item_log["repositories"].append(full)
            query_repos += 1
            if len(seen_repos) >= max_repos or len(real_candidates) + len(other_candidates) >= max_candidates:
                break
            repo_meta, meta_error = eng._repo_meta(full)
            if meta_error or not isinstance(repo_meta, dict):
                sources.append({
                    "source_id": "github-" + base.lower_slug(full), "repo": full,
                    "url": f"https://github.com/{full}", "kind": "github_phase5_discovery",
                    "health_status": "degraded", "errors": [meta_error or "no repository metadata"],
                    "http_403_observed": "403" in str(meta_error), "treated_as_missing": False,
                    "license_status": "unknown", "license_evidence": "repository metadata could not be read",
                    "candidates_found": 0, "acquired_models": 0, "rejected": 0, "checked_on": now_iso(),
                    "rate_limit_policy": "GitHub API with token, bounded retries; 403 is source health, never missing coverage",
                })
                continue
            branch = str(repo_meta.get("default_branch") or "main")
            tree, tree_error = eng._probe_tree(full, branch)
            if tree_error or not tree:
                sources.append({
                    "source_id": "github-" + base.lower_slug(full), "repo": full, "branch": branch,
                    "url": f"https://github.com/{full}", "kind": "github_phase5_discovery",
                    "health_status": "degraded", "errors": [tree_error or "empty tree"],
                    "http_403_observed": "403" in str(tree_error), "treated_as_missing": False,
                    "license_status": "unknown", "license_evidence": "repository tree could not be read",
                    "candidates_found": 0, "acquired_models": 0, "rejected": 0, "checked_on": now_iso(),
                    "rate_limit_policy": "GitHub API with token, bounded retries; 403 is source health, never missing coverage",
                })
                continue
            license_obj = repo_meta.get("license") if isinstance(repo_meta.get("license"), dict) else {}
            spdx = str(license_obj.get("spdx_id") or "") if license_obj else ""
            license_files = [p for p in tree if Path(p).name.upper().startswith(("LICENSE", "LICENCE", "COPYING"))]
            supported = v1.global_license_info(spdx or "").get("supported") is True
            if "NOASSERTION" in spdx.upper():
                supported = False
            if supported and license_files:
                info = v1.global_license_info(spdx)
                group = eng.license_group_for(info.get("license_id"))
                evidence = (f"GitHub API repository licence {spdx}; tree contains {', '.join(license_files[:3])}; "
                            "persisted per-file evidence. Repository-level licence covers this file and is recorded; "
                            "any per-model author credit is kept in the record.")
            else:
                info = eng.unknown_license_info(spdx or "licence not stated", f"https://github.com/{full}")
                group = "UNKNOWN_OR_UNVERIFIED"
                evidence = (f"GitHub API licence: {spdx or 'none'}; licence files in tree: "
                            f"{', '.join(license_files) or 'none'}. Per-asset licence not verified; kept in "
                            "UNKNOWN_OR_UNVERIFIED and commercial use is never assumed.")
            source_id = "github-" + base.lower_slug(full)
            repo_added: list[dict[str, Any]] = []
            for path, blob in sorted(tree.items()):
                low_path = base.norm_text(path)
                if not str(path).lower().endswith((".glb", ".gltf", ".obj", ".stl")):
                    continue
                try:
                    if int(blob.get("size") or 0) > eng.MAX_FILE_BYTES:
                        continue
                except (TypeError, ValueError):
                    pass
                if any(base.has_token(low_path, t) for t in p3.EXCLUDE_PATH_TOKENS_PHASE3):
                    continue
                if not any(base.has_token(low_path, t) for t in p3.VEHICLE_TOKENS_PHASE3):
                    continue
                name = Path(path).stem.replace("_", " ").replace("-", " ").strip()
                if not name:
                    continue
                brand, model, country, is_real = v1.identify_vehicle(name, known)
                if is_real and base.norm_text(model) == base.norm_text(brand):
                    is_real = False
                cand_id = Path(path).stem
                if cand_id in seen_candidate_ids:
                    continue
                cand = {
                    "source_id": source_id, "source_repo": full, "source_branch": branch,
                    "source_candidate_id": cand_id, "source_name": name,
                    "brand": brand if is_real else "Generic", "model": model if is_real else name,
                    "year": None, "generation": None, "variant": None,
                    "country_hint": country, "is_real": is_real, "is_concept": False,
                    "source_kind": "github_phase5_discovery", "file_path": path,
                    "download_url": v1.raw_url(full, branch, path),
                    "download_url_fallbacks": [],
                    "source_url": f"https://github.com/{full}/blob/{branch}/{urllib.parse.quote(path, safe='/')}",
                    "source_page": f"https://github.com/{full}",
                    "author": full.split("/")[0],
                    "credit": f"{full} — {spdx or 'licence not stated'} ({'known' if supported else 'unknown'})",
                    "license_raw": spdx or "unknown", "license_group": group,
                    "licence_info": info, "licence_evidence": evidence + f" File path: {path}.",
                    "authenticity_evidence": (
                        f"Discovered vehicle file '{path}' in {full}; file name '{name}' identifies the "
                        f"{brand} {model} as a real production vehicle model. Identity is based on the source "
                        "file name and is not an OEM endorsement."
                        if is_real else
                        f"Discovered vehicle-like file '{path}' in {full}; name '{name}' did not match a known "
                        "production make, so it is treated as a generic vehicle and never counted as real."
                    ),
                    "original_filename": Path(path).name, "thumbnail_url": None,
                    "size_hint_bytes": blob.get("size"), "file_exists_in_tree": True,
                    "licence_evidence_date": now_iso()[:10],
                }
                repo_added.append(cand)
                if len(repo_added) >= 4:
                    break
            if repo_added:
                for cand in repo_added:
                    seen_candidate_ids.add(str(cand["source_candidate_id"]))
                    if cand.get("is_real") is True:
                        real_candidates.append(cand)
                    else:
                        other_candidates.append(cand)
                sources.append({
                    "source_id": source_id, "repo": full, "branch": branch,
                    "url": f"https://github.com/{full}", "kind": "github_phase5_discovery",
                    "health_status": "ok", "errors": [], "http_403_observed": False,
                    "treated_as_missing": False,
                    "license_status": "known" if supported else "unknown",
                    "license_evidence": evidence, "api_spdx": spdx or None,
                    "license_files": license_files, "candidates_found": len(repo_added),
                    "acquired_models": 0, "rejected": 0, "checked_on": now_iso(),
                    "rate_limit_policy": "GitHub API with token, bounded retries; 403 is source health, never missing coverage",
                })
            else:
                sources.append({
                    "source_id": source_id, "repo": full, "branch": branch,
                    "url": f"https://github.com/{full}", "kind": "github_phase5_discovery",
                    "health_status": "ok_candidate_only_no_vehicle_file_matched", "errors": [],
                    "http_403_observed": False, "treated_as_missing": False,
                    "license_status": "known" if supported else "unknown",
                    "license_evidence": evidence, "api_spdx": spdx or None,
                    "license_files": license_files, "candidates_found": 0,
                    "acquired_models": 0, "rejected": 0, "checked_on": now_iso(),
                    "rate_limit_policy": "GitHub API with token, bounded retries; 403 is source health, never missing coverage",
                })
        query_log.append(item_log)
    candidates = real_candidates[:max_candidates]
    room = max(0, min(12, max_candidates - len(candidates)))
    candidates.extend(other_candidates[:room])
    return candidates, sources, query_log


def collect_raw_discovery_phase5(known: dict[str, tuple[str, str | None]],
                                    previous: list[dict[str, Any]], staging_dir: Path | str | None,
                                    include_dynamic: bool = True, max_dynamic_repos: int = 60,
                                    max_dynamic_candidates: int = 36) -> dict[str, Any]:
    candidates: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    query_log: list[dict[str, Any]] = [
        {"query": "bulk GitHub repository queries: pedrosoandre/carros (cars.json + assets), "
                   "vevalabs/openx-assets (latest release openx-assets-glb.zip), coopercodes/bmwGLB (tree + GLB), "
                   "KhronosGroup/glTF-Sample-Assets (Models/<model>/README.md licence)",
         "error": None, "repositories": [p4.CARROS_REPO, p4.OPENX_REPO, p4.COOPERCODES_REPO, KHRONOS_REPO]},
    ]
    dynamic_error: str | None = None
    carros, carros_meta = p4.carros_bulk_candidates(known, previous)
    candidates.extend(carros)
    sources.append(carros_meta)
    openx, openx_meta = p4.openx_release_candidates(known, previous, staging_dir)
    candidates.extend(openx)
    sources.append(openx_meta)
    coop, coop_meta = p4.coopercodes_candidates(previous)
    candidates.extend(coop)
    sources.append(coop_meta)
    khronos, khronos_meta = khronos_sample_candidates(known, previous)
    candidates.extend(khronos)
    sources.append(khronos_meta)
    previous_repos = {str(r.get("source_repo") or "").lower() for r in previous if r.get("source_repo")}
    bulk_repos = {p4.CARROS_REPO.lower(), p4.OPENX_REPO.lower(), p4.COOPERCODES_REPO.lower(),
                  KHRONOS_REPO.lower(), "erfanmo77/gltf-research-scenes", "robdegeorge/octave",
                  "yassinsolim/nordschleife-racer"}
    if include_dynamic:
        try:
            dyn, dyn_sources, dyn_log = dynamic_phase5_candidates(
                known, previous_repos | bulk_repos, max_repos=max_dynamic_repos,
                max_candidates=max_dynamic_candidates)
            candidates.extend(dyn)
            sources.extend(dyn_sources)
            query_log.extend(dyn_log or [])
        except Exception as exc:  # noqa: BLE001
            dynamic_error = str(exc)
    for item in list(p3.BLOCKED_SOURCES) + p4.PHASE4_EXTRA_BLOCKED:
        sources.append({
            "source_id": item["source_id"], "repo": item.get("url"), "url": item["url"],
            "kind": item["kind"], "health_status": item["status"], "errors": [item["reason"]],
            "http_403_observed": "403" in item["reason"], "treated_as_missing": False,
            "license_status": "not_applicable_or_unknown", "license_evidence": item["reason"],
            "candidates_found": 0, "acquired_models": 0, "rejected": 0, "checked_on": now_iso(),
            "rate_limit_policy": "source documented as blocked/deferred; never counted as missing coverage",
        })
    bulk_ids = {"github-pedrosoandre-carros", "github-vevalabs-openx-assets", "github-coopercodes-bmwglb",
                "github-khronos-gltf-sample-assets"}
    for s in sources:
        sid = s.get("source_id")
        if sid in bulk_ids:
            s["candidates_found"] = sum(1 for c in candidates if c.get("source_id") == sid)
            s.setdefault("acquired_models", 0)
    meta = {
        "generated_on": now_iso(), "github_search_queries": query_log, "queries": query_log,
        "dynamic_error": dynamic_error,
        "bulk_carros_candidates": len(carros), "openx_release_candidates": len(openx),
        "curated_coopercodes_candidates": len(coop), "khronos_sample_candidates": len(khronos),
        "dynamic_candidates": len(candidates) - len(carros) - len(openx) - len(coop) - len(khronos),
        "raw_candidates": len(candidates), "sources_checked": len(sources),
        "source_errors": [s for s in sources if s.get("errors")],
        "note": ("Phase 5 continues the automatic multi-source discovery: the verified bulk libraries are re-checked "
                 "(already-acquired candidates are not re-downloaded), the Khronos glTF-Sample-Assets vehicle samples "
                 "are read with their own model README licence evidence as generic assets, and a wider dynamic GitHub "
                 "search runs with new queries. Blocked/deferred sources are documented with exact reasons. "
                 "No placeholder GLB is created."),
    }
    return {"meta": meta, "sources": sources, "candidates": candidates}


# --------------------------------------------------------------------------
# Record wrapper, index, thumbnails
# --------------------------------------------------------------------------
def make_record(glb_bytes: bytes, glb: Any, cand: dict[str, Any], staging_path: Path,
                release_tag: str, used_asset_ids: set[str], used_vehicle_ids: set[str],
                used_filenames: set[str], conversion_status: str) -> dict[str, Any]:
    record = copy.deepcopy(ORIGINAL_P4_MAKE_RECORD(
        glb_bytes, glb, cand, staging_path, release_tag,
        used_asset_ids, used_vehicle_ids, used_filenames, conversion_status))
    record["asset_origin"] = PHASE5_ORIGIN
    record["phase"] = "phase5_mass_acquisition"
    record["publication_status"] = "acquired_release_asset"
    record["acquisition_source_family"] = (
        "github_sample_assets_library" if cand.get("source_kind") == "github_curated_generic_sample_model" else
        "github_dynamic_discovery" if cand.get("source_kind") == "github_phase5_discovery" else
        record.get("acquisition_source_family") or "github_dynamic_discovery"
    )
    record["phase5_quality_grade"] = p4.phase4_quality_grade(record)
    record["x_ray_ready"] = False
    return record


def build_index(records: list[dict[str, Any]]) -> dict[str, Any]:
    index = ORIGINAL_P4_BUILD_INDEX(records)
    by_id = {str(r.get("vehicle_id")): r for r in records if r.get("vehicle_id")}
    counts = index.setdefault("counts", {})
    phase5_records = [r for r in records if r.get("asset_origin") == PHASE5_ORIGIN]
    counts["phase5_new_records"] = len(phase5_records)
    counts["phase5_new_real_vehicle_models"] = sum(
        1 for r in phase5_records if r.get("real_production_vehicle") is True)
    counts["phase5_new_glb_bytes"] = sum(int(r.get("size_bytes") or 0) for r in phase5_records)
    for entry in index.get("vehicles") or []:
        if not isinstance(entry, dict):
            continue
        record = by_id.get(str(entry.get("vehicle_id")))
        if record:
            entry["phase5_quality_grade"] = record.get("phase5_quality_grade") or p4.phase4_quality_grade(record)
            entry["is_phase5_record"] = record.get("asset_origin") == PHASE5_ORIGIN
    index["generated_by"] = "07_TOOLS_AND_CONVERSION/Real_Vehicles/acquire_global_vehicles_phase5.py"
    index["note"] = ("Combined global real + generic/concept vehicle index for Phase 5. Viewer and Garage read this "
                     "index. X-Ray Ready stays false everywhere; x_ray_score, strict_complete_checks, "
                     "mechanical_completeness and phase5_quality_grade are explicit evidence.")
    return index


def write_thumbnail_svg(record: dict[str, Any]) -> tuple[str | None, str | None]:
    """Deterministic metadata-card SVG thumbnail (not a fake render)."""
    vehicle_id = str(record.get("vehicle_id") or "vehicle")
    safe = re.sub(r"[^a-z0-9-]+", "-", vehicle_id.lower()).strip("-") or "vehicle"
    path = THUMBNAILS / f"{safe}.svg"
    path.parent.mkdir(parents=True, exist_ok=True)
    brand = html.escape(str(record.get("brand") or "Unknown"))
    model = html.escape(str(record.get("model") or ""))
    year = html.escape(str(record.get("year") or record.get("model_years") or "year unknown"))
    grade = html.escape(str(record.get("phase5_quality_grade") or p4.phase4_quality_grade(record)))
    licence = html.escape(str(record.get("licence") or "UNKNOWN"))
    cls = html.escape(str(record.get("global_classification") or ""))
    triangles = int(record.get("triangle_count") or 0)
    car = (
        '<path d="M40 112 L58 112 L70 84 L132 84 L152 112 L212 112 L226 126 L226 140 L44 140 L32 126 Z" '
        'fill="#4dd0e1" stroke="#b2ebf2" stroke-width="3"/>'
        '<circle cx="74" cy="140" r="14" fill="#263238" stroke="#b2ebf2" stroke-width="3"/>'
        '<circle cx="186" cy="140" r="14" fill="#263238" stroke="#b2ebf2" stroke-width="3"/>'
    )
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="320" height="180" viewBox="0 0 320 180">
<defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0f2027"/><stop offset="1" stop-color="#203a43"/></linearGradient></defs>
<rect width="320" height="180" fill="url(#bg)"/>
<g opacity="0.55">{car}</g>
<text x="12" y="28" fill="#ffffff" font-family="Arial, sans-serif" font-size="17" font-weight="700">{brand} {model}</text>
<text x="12" y="48" fill="#b2ebf2" font-family="Arial, sans-serif" font-size="12">{year} · {cls} · phase5 grade {grade}</text>
<text x="12" y="166" fill="#90a4ae" font-family="Arial, sans-serif" font-size="11">{triangles} triangles · {licence}</text>
</svg>
'''
    if not path.is_file() or path.read_text(encoding="utf-8") != svg:
        path.write_text(svg, encoding="utf-8")
    rel = path.relative_to(ROOT).as_posix()
    return rel, RAW_BRANCH_PREFIX + urllib.parse.quote(rel, safe="/")


def write_phase5_thumbnails(records: list[dict[str, Any]]) -> int:
    count = 0
    for r in records:
        if r.get("asset_origin") != PHASE5_ORIGIN:
            continue
        rel, url = write_thumbnail_svg(r)
        if rel:
            r["thumbnail_path"] = rel
            r["thumbnail_url"] = url
            r["thumbnail_status"] = "generated_metadata_card_svg"
            r["thumbnail_source"] = "deterministic metadata card (not a rendered image)"
            count += 1
    return count
