#!/usr/bin/env python3
"""Phase 4 engine: multi-source bulk real-vehicle GLB discovery and acquisition.

Adds verified bulk sources (pedrosoandre/carros 532 models, vevalabs/openx-assets
release archive, coopercodes/bmwGLB), archive extraction, source metadata
preservation, Phase 4 quality grades, thumbnails and the Phase 4 index while
keeping every previously validated record unchanged.
"""
from __future__ import annotations

import copy
import hashlib
import html
import json
import re
import sys
import urllib.parse
import zipfile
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

GLOBAL = ROOT / "GLOBAL_VEHICLE_ASSETS"
MANIFESTS = GLOBAL / "MANIFESTS"
REPORTS = GLOBAL / "REPORTS"
THUMBNAILS = GLOBAL / "THUMBNAILS" / "phase4"
DEFAULT_RELEASE_TAG = "global-vehicle-glb-v4"
PHASE4_ORIGIN = "global_completion_phase4"
ORIGINAL_BUILD_INDEX = p3.build_global_index_v3
WORK_BRANCH = "workstream/obd-ai-diagnostics-prep"
RAW_BRANCH_PREFIX = f"https://raw.githubusercontent.com/{v1.OWN_REPO}/{WORK_BRANCH}/"
CARROS_REPO = "pedrosoandre/carros"
CARROS_BRANCH = "main"
CARROS_RAW = f"https://raw.githubusercontent.com/{CARROS_REPO}/{CARROS_BRANCH}/"
CARROS_JSON_URL = CARROS_RAW + "cars.json"
OPENX_REPO = "vevalabs/openx-assets"
COOPERCODES_REPO = "coopercodes/bmwGLB"
MAX_ZIP_BYTES = 64 * 1024 * 1024
CAR_CATEGORY_LABELS = {
    "sports": "Sports car", "sedan": "Sedan", "coupe": "Coupe", "suv": "SUV",
    "hatchback": "Hatchback", "wagon": "Station wagon", "minivan": "Minivan",
    "van": "Van", "pickup": "Pickup", "utility": "Utility vehicle",
}

PHASE4_EXTRA_BLOCKED = [
    {"source_id": "erfanmo77-gltf-research-scenes", "url": "https://github.com/ErfanMo77/gltf-research-scenes",
     "kind": "github_release_zip_scene_bundle", "status": "deferred_oversized_release_bundle",
     "reason": "Release v1.4.0 gltf_research_scenes_glb.zip is 1,324,979,446 bytes (61 GLBs / 31 scenes); its two real production vehicle scenes (bmw-m6 CC0-1.0 and pontiac-gto CC0-1.0) were identified but the 1.3 GB aggregate bundle is deferred from this run and not counted as acquired."},
    {"source_id": "robdegeorge-octave", "url": "https://github.com/RobDeGeorge/OCTAVE",
     "kind": "multipart_rigged_vehicle_glbs", "status": "blocked_multipart_no_single_complete_glb",
     "reason": "OCTAVE ships the Jeep TJ and BMW 330i ZHP as multiple part GLBs (body.glb, door_front_left.glb, hood.glb, trunk.glb, wheel_*.glb) plus rig.json; there is no single complete vehicle GLB, and part GLBs are not counted as complete vehicles."},
    {"source_id": "yassinsolim-nordschleife-racer", "url": "https://github.com/yassinsolim/nordschleife-racer",
     "kind": "open_source_racing_game", "status": "blocked_models_not_committed",
     "reason": "The repository is the engine source only; its 9 real-car GLB models are third-party Sketchfab meshes loaded at runtime by the live site and are not committed in the repository, so no model is counted as acquired."},
    {"source_id": "sketchfab-poly-pizza-etc", "url": "https://sketchfab.com/",
     "kind": "public_3d_model_archives", "status": "blocked_login_or_api_key",
     "reason": "Sketchfab original downloads require authentication; Poly Pizza bulk API needs a key; Free3D/GrabCAD/Blend Swap/CGTrader/TurboSquid need login or purchase. Public metadata only is not counted as acquired."},
    {"source_id": "nvidia-simready", "url": "https://build.nvidia.com/",
     "kind": "open_simulation_asset_library", "status": "blocked_login_or_licence_checks",
     "reason": "NVIDIA SimReady asset downloads require an account and per-asset licence checking; no unauthenticated bulk repository was found in this run."},
]


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _licence_info_for(label: object) -> dict[str, Any]:
    info = v1.global_license_info(label)
    if not info.get("supported"):
        info = eng.unknown_license_info(str(label or "licence not stated"), None)
    return info


def _licence_from_credit(label: object, source_url: object = None) -> dict[str, Any]:
    text = str(label or "").strip().lower()
    if "sharealike" in text or "share alike" in text or "by-sa" in text or "by-sa" in text.replace(" ", ""):
        info = _licence_info_for("CC-BY-SA-4.0")
    elif "attribution" in text or "cc by" in text or "by" == text:
        info = _licence_info_for("CC-BY-4.0")
    else:
        info = eng.unknown_license_info(str(label or "licence not stated"), source_url)
    return info


def ensure_archive(staging_dir: Path | str | None, url: str, *, timeout: int = 180,
                   max_bytes: int = MAX_ZIP_BYTES) -> tuple[Path | None, str | None]:
    if not staging_dir:
        return None, "no staging directory provided for archive"
    staging = Path(staging_dir).resolve()
    staging.mkdir(parents=True, exist_ok=True)
    cache = staging / ("archive_" + hashlib.sha256(url.encode("utf-8")).hexdigest()[:20] + ".zip")
    if cache.is_file() and cache.stat().st_size > 0:
        return cache, None
    data, error = base.request_bytes(url, max_bytes=max_bytes, timeout=timeout, retries=3)
    if error is not None or data is None:
        return None, error or "empty archive response"
    cache.write_bytes(data)
    return cache, None


def _year_in_text(text: str) -> int | None:
    for match in re.finditer(r"(?<!\d)((?:19|20)\d{2})(?!\d)", text):
        year = int(match.group(1))
        if 1900 <= year <= 2035:
            return year
    return None


def _credit_text(credit: dict[str, Any]) -> str:
    author = str(credit.get("author") or "unknown author")
    source_name = str(credit.get("sourceName") or "")
    license_text = str(credit.get("license") or "licence not stated")
    return f"{source_name} by {author}, {license_text}"


# --------------------------------------------------------------------------
# Bulk source A: pedrosoandre/carros (532 real-vehicle GLBs, CC BY / CC BY-SA)
# --------------------------------------------------------------------------
def carros_bulk_candidates(known: dict[str, tuple[str, str | None]],
                            previous: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    existing_keys = {(str(r.get("source_id")), str(r.get("source_candidate_id"))) for r in previous}
    existing_urls = {str(r.get("download_url")) for r in previous if r.get("download_url")}
    meta: dict[str, Any] = {
        "source_id": "github-pedrosoandre-carros", "repo": CARROS_REPO,
        "url": f"https://github.com/{CARROS_REPO}", "branch": CARROS_BRANCH,
        "kind": "github_bulk_real_vehicle_library", "checked_on": now_iso(),
        "license_status": "known", "candidates": 0, "catalog_count": 0,
        "license_evidence": ("pedrosoandre/carros README and LICENSE-3D-MODELS.md: the 3D models are CC BY 4.0 "
                             "(one is CC BY-SA 4.0), filtered through the Sketchfab Data API to licences that allow "
                             "commercial use and derivative works; CREDITS.md/cars.json carry per-model author, source "
                             "and licence. Permanent repository licence evidence, not an assumed permission."),
    }
    data, error = base.request_bytes(CARROS_JSON_URL, max_bytes=8_000_000, timeout=90, retries=4)
    if error is not None or data is None:
        meta.update({"error": error or "cars.json download failed", "health_status": "degraded",
                     "http_403_observed": "403" in str(error)})
        return [], meta
    try:
        doc = json.loads(data.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        meta.update({"error": f"cars.json parse failed: {exc}", "health_status": "degraded"})
        return [], meta
    cars = doc.get("cars") if isinstance(doc, dict) else []
    meta["catalog_count"] = len(cars) if isinstance(cars, list) else 0
    meta["declared_count"] = doc.get("count") if isinstance(doc, dict) else None
    meta["declared_total_bytes"] = doc.get("totalBytes") if isinstance(doc, dict) else None
    candidates: list[dict[str, Any]] = []
    for car in cars or []:
        if not isinstance(car, dict):
            continue
        cid = str(car.get("id") or "").strip()
        file_name = str(car.get("file") or "").strip()
        brand_raw = str(car.get("brand") or "").strip()
        model = str(car.get("model") or "").strip()
        if not cid or not file_name or not brand_raw or not model:
            continue
        generic = base.norm_text(brand_raw) in {"generico", "generic"}
        brand = "Generic" if generic else brand_raw
        credit = car.get("credit") if isinstance(car.get("credit"), dict) else {}
        license_label = str(credit.get("license") or "licence not stated")
        info = _licence_from_credit(license_label, credit.get("sourceUrl"))
        licence_id = info.get("license_id")
        licence = str(info.get("licence") or "UNKNOWN")
        source_url = f"https://github.com/{CARROS_REPO}/blob/{CARROS_BRANCH}/{urllib.parse.quote('assets/' + file_name, safe='/')}"
        download_url = CARROS_RAW + "assets/" + urllib.parse.quote(file_name, safe="/")
        fallback = f"https://cdn.jsdelivr.net/gh/{CARROS_REPO}@{CARROS_BRANCH}/assets/" + urllib.parse.quote(file_name, safe="/")
        years = car.get("years") if isinstance(car.get("years"), list) else []
        start = years[0] if len(years) > 0 else None
        end = years[1] if len(years) > 1 else None
        year = int(start) if isinstance(start, (int, float)) and isinstance(end, (int, float)) \
            and int(start) == int(end) and 1900 <= int(start) <= 2035 else None
        model_years = None
        if isinstance(start, (int, float)) and isinstance(end, (int, float)) and start and end and start > 0 and end > 0:
            model_years = str(int(start)) if int(start) == int(end) else f"{int(start)}-{int(end)}"
        category = str(car.get("category") or "").strip()
        source_name = str(credit.get("sourceName") or f"{brand} {model}").strip()
        evidence = (
            "pedrosoandre/carros README says '530 modelos ... todos com licença de uso comercial' and "
            "LICENSE-3D-MODELS.md records that models are CC BY 4.0 (one is CC BY-SA 4.0) and were downloaded "
            "from Sketchfab with a commercial-use licence filter; cars.json credit: "
            f"'{source_name}' by {credit.get('author') or 'unknown author'} — {license_label} — {credit.get('sourceUrl') or 'source URL not stated'}."
        )
        auth = (
            f"pedrosoandre/carros cars.json id '{cid}' identifies brand '{brand_raw}' model '{model}' "
            f"(years {years}, category {category}) as a car sold in Brazil; original Sketchfab work "
            f"'{source_name}' by {credit.get('author') or 'unknown author'}. Cars.json is the catalogue metadata; no OEM endorsement is claimed."
            if not generic else
            f"pedrosoandre/carros cars.json labels '{brand_raw}' as 'Genérico': a generic vehicle model, never counted as a real production vehicle."
        )
        key = ("github-pedrosoandre-carros", cid)
        if key in existing_keys or download_url in existing_urls:
            continue
        size_hint = int(car.get("bytes") or 0) or None
        candidates.append({
            "source_id": "github-pedrosoandre-carros", "source_repo": CARROS_REPO,
            "source_branch": CARROS_BRANCH, "source_candidate_id": cid, "source_name": source_name,
            "brand": brand, "model": model, "year": year, "generation": None, "variant": None,
            "country_hint": None, "is_real": not generic, "is_concept": False,
            "source_kind": "github_bulk_real_vehicle_library", "file_path": "assets/" + file_name,
            "download_url": download_url, "download_url_fallbacks": [fallback],
            "source_url": source_url, "source_page": f"https://github.com/{CARROS_REPO}",
            "original_source_url": credit.get("sourceUrl"), "original_source_title": source_name,
            "author": credit.get("author"), "author_url": credit.get("authorUrl"),
            "credit": f"{source_name} by {credit.get('author') or 'unknown author'} — {license_label} — {credit.get('sourceUrl') or 'source URL not stated'}",
            "license_raw": license_label, "license_id": licence_id, "license_group": eng.license_group_for(licence_id, licence),
            "licence": licence, "licence_info": info, "licence_url": info.get("licence_url") or credit.get("sourceUrl"),
            "licence_evidence": evidence, "authenticity_evidence": auth,
            "original_filename": file_name, "thumbnail_url": None,
            "size_hint_bytes": size_hint, "file_exists_in_tree": True,
            "model_years": model_years, "year_basis": "source_metadata" if year else "not_stated",
            "body_style": category, "vehicle_category": CAR_CATEGORY_LABELS.get(category, "Car"),
            "markets": ["global", "brazil"],
            "paint_materials": (car.get("paint") or {}).get("materials") if isinstance(car.get("paint"), dict) else None,
            "paint_textured": (car.get("paint") or {}).get("textured") if isinstance(car.get("paint"), dict) else None,
            "paint_confidence": (car.get("paint") or {}).get("confidence") if isinstance(car.get("paint"), dict) else None,
            "source_metadata": {"carros_id": cid, "declared_bytes": car.get("bytes"), "years": years, "category": category},
            "licence_evidence_date": now_iso()[:10],
        })
    meta["candidates"] = len(candidates)
    meta["health_status"] = "ok" if candidates else "ok_no_new_candidates"
    meta["errors"] = []
    meta["http_403_observed"] = False
    meta["treated_as_missing"] = False
    return candidates, meta


# --------------------------------------------------------------------------
# Bulk source B: vevalabs/openx-assets release GLB archive
# --------------------------------------------------------------------------
def openx_release_candidates(known: dict[str, tuple[str, str | None]], previous: list[dict[str, Any]],
                              staging_dir: Path | str | None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    existing_keys = {(str(r.get("source_id")), str(r.get("source_candidate_id"))) for r in previous}
    meta: dict[str, Any] = {
        "source_id": "github-vevalabs-openx-assets", "repo": OPENX_REPO,
        "url": f"https://github.com/{OPENX_REPO}", "kind": "github_release_glb_archive",
        "checked_on": now_iso(), "license_status": "known", "candidates": 0,
        "license_evidence": ("vevalabs/openx-assets README.adoc: all contents including simulation assets are "
                             "distributed under MPL-2.0 unless otherwise noted; portions of 3D assets are derived "
                             "from CC BY 4.0. LICENSES/MPL-2.0.txt, LICENSES/CC-BY-4.0.txt and REUSE.toml are present."),
    }
    release, error = v1.github_json(f"https://api.github.com/repos/{OPENX_REPO}/releases/latest")
    digest = ""
    url = ""
    if error or not isinstance(release, dict):
        # GitHub API rate-limited or unavailable: the documented latest release asset is used
        # directly (its SHA-256 digest is checked in the batch-verify step when available).
        fallback_tag = "20261015"
        url = f"https://github.com/{OPENX_REPO}/releases/download/{fallback_tag}/openx-assets-glb.zip"
        meta.update({
            "release_tag": fallback_tag,
            "release_url": f"https://github.com/{OPENX_REPO}/releases/tag/{fallback_tag}",
            "archive_url": url, "archive_size": 19_887_432, "archive_digest": None,
            "api_error": error or "latest release metadata unavailable",
            "http_403_observed": "403" in str(error),
            "health_status": "degraded_api_fallback_direct_release_url",
        })
    else:
        meta["release_tag"] = release.get("tag_name")
        meta["release_url"] = release.get("html_url") or f"https://github.com/{OPENX_REPO}/releases"
        asset = None
        for item in release.get("assets") or []:
            if isinstance(item, dict) and str(item.get("name") or "").lower() == "openx-assets-glb.zip":
                asset = item
                break
        if asset is None:
            meta.update({"error": "openx-assets-glb.zip not found in latest release", "health_status": "degraded"})
            return [], meta
        url = str(asset.get("browser_download_url") or "")
        meta["archive_url"] = url
        meta["archive_size"] = asset.get("size")
        meta["archive_digest"] = asset.get("digest")
        digest = str(asset.get("digest") or "")
        if not url.startswith("https://"):
            meta.update({"error": "release asset URL is not https", "health_status": "degraded"})
            return [], meta
    cache, cache_error = ensure_archive(staging_dir, url, timeout=240)
    if cache_error or cache is None:
        meta.update({"error": f"release archive download failed: {cache_error}", "health_status": "degraded"})
        return [], meta
    if digest.startswith("sha256:"):
        actual = base.sha256_bytes(cache.read_bytes())
        if actual != digest.split(":", 1)[1].strip():
            meta.update({"error": "openx release archive SHA-256 differs from GitHub digest", "health_status": "degraded"})
            return [], meta
    candidates: list[dict[str, Any]] = []
    try:
        with zipfile.ZipFile(cache) as zf:
            entries = [info for info in zf.infolist() if not info.is_dir() and info.filename.lower().endswith(".glb")]
            meta["archive_glb_entries"] = len(entries)
            for info in entries:
                path = info.filename
                stem = Path(path).stem
                raw_name = stem.replace("_", " ").replace("-", " ").strip()
                year_match = re.search(r"(?<!\d)((?:19|20)\d{2})(?!\d)", raw_name)
                year = int(year_match.group(1)) if year_match else None
                name_no_year = re.sub(r"(?<!\d)(?:19|20)\d{2}(?!\d)", " ", raw_name)
                name_no_year = re.sub(r"\s+", " ", name_no_year).strip()
                brand, model, _country, is_real = v1.identify_vehicle(name_no_year, known)
                generic = (brand == "Generic")
                if generic:
                    brand_out, model_out = "Generic", raw_name
                else:
                    brand_out, model_out = brand, (model or name_no_year)
                cid = stem
                if ("github-vevalabs-openx-assets", cid) in existing_keys:
                    continue
                info_lic = _licence_info_for("MPL-2.0")
                source_name = f"{brand_out} {model_out}" + (f" {year}" if year else "")
                evidence = (
                    "vevalabs/openx-assets README.adoc states all contents including simulation assets are "
                    "distributed under MPL-2.0 unless otherwise noted and portions of 3D assets derive from CC BY 4.0; "
                    f"LICENSES/MPL-2.0.txt, LICENSES/CC-BY-4.0.txt and REUSE.toml are present; GitHub release asset "
                    f"openx-assets-glb.zip ({meta.get('release_tag')}) contains this GLB at {path}."
                )
                auth = (
                    f"vevalabs/openx-assets release body lists 37 vehicles (24 branded, 13 generic) and the README gallery names "
                    f"'{source_name}'; zip entry '{path}' identifies a real-world {brand_out} {model_out} model. "
                    "The repository describes OpenMATERIAL simulation assets based on real-world vehicle models; no OEM endorsement is claimed."
                    if not generic else
                    f"vevalabs/openx-assets release body lists 13 generic vehicles; zip entry '{path}' is a generic simulation vehicle, never counted as real."
                )
                candidates.append({
                    "source_id": "github-vevalabs-openx-assets", "source_repo": OPENX_REPO,
                    "source_branch": meta.get("release_tag") or "main", "source_candidate_id": cid,
                    "source_name": source_name, "brand": brand_out, "model": model_out,
                    "year": year, "generation": None, "variant": None, "country_hint": None,
                    "is_real": not generic, "is_concept": False,
                    "source_kind": "github_release_glb_archive", "file_path": path,
                    "archive_url": url, "archive_entry": path,
                    "download_url": url, "download_url_fallbacks": [],
                    "source_url": meta.get("release_url") or f"https://github.com/{OPENX_REPO}/releases",
                    "source_page": meta.get("release_url") or f"https://github.com/{OPENX_REPO}/releases",
                    "original_source_url": f"https://github.com/{OPENX_REPO}/tree/main/src/vehicles",
                    "author": "vevalabs/openx-assets",
                    "credit": f"vevalabs/openx-assets — MPL-2.0 (portions CC BY 4.0) — release {meta.get('release_tag')}",
                    "license_raw": "MPL-2.0", "license_id": "MPL-2.0", "license_group": "COMMERCIAL_ALLOWED",
                    "licence": "MPL-2.0", "licence_info": info_lic,
                    "licence_url": info_lic.get("licence_url"),
                    "licence_evidence": evidence, "authenticity_evidence": auth,
                    "original_filename": Path(path).name, "thumbnail_url": None,
                    "size_hint_bytes": info.file_size, "file_exists_in_tree": True,
                    "year_basis": "source_metadata" if year else "not_stated",
                    "body_style": None, "markets": ["global"],
                    "source_metadata": {"archive_entry": path, "archive_sha256": digest,
                                         "release_tag": meta.get("release_tag")},
                    "licence_evidence_date": now_iso()[:10],
                })
    except Exception as exc:  # noqa: BLE001
        meta.update({"error": f"openx archive inspection failed: {exc}", "health_status": "degraded"})
        return candidates, meta
    meta["candidates"] = len(candidates)
    if not str(meta.get("health_status") or "").startswith("degraded"):
        meta["health_status"] = "ok" if candidates else "ok_no_new_candidates"
    meta["errors"] = meta.get("errors") or []
    meta["http_403_observed"] = bool(meta.get("http_403_observed"))
    meta["treated_as_missing"] = False
    return candidates, meta


# --------------------------------------------------------------------------
# Curated source C: coopercodes/bmwGLB (CC BY 4.0 BMW M4 Competition)
# --------------------------------------------------------------------------
def coopercodes_candidates(previous: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    existing_keys = {(str(r.get("source_id")), str(r.get("source_candidate_id"))) for r in previous}
    meta = {
        "source_id": "github-coopercodes-bmwglb", "repo": COOPERCODES_REPO,
        "url": f"https://github.com/{COOPERCODES_REPO}", "branch": "main",
        "kind": "github_curated_real_vehicle_glb", "checked_on": now_iso(),
        "license_status": "known", "candidates": 0,
        "license_evidence": ("coopercodes/bmwGLB README: '\"BMW M4 Competition M Package\" by SR.T Performance is "
                             "licensed under Creative Commons Attribution (http://creativecommons.org/licenses/by/4.0/). "
                             "The README and Sketchfab source URL are the licence evidence."),
        "http_403_observed": False, "treated_as_missing": False, "errors": [],
    }
    tree, tree_error = eng._probe_tree(COOPERCODES_REPO, "main")
    meta["tree_error"] = tree_error
    path = "bmw_m4_competition_m_package.glb"
    info_blob = tree.get(path) if tree else None
    if tree and not info_blob:
        meta["health_status"] = "degraded"
        meta["errors"] = [tree_error or "bmw_m4_competition_m_package.glb not found in tree"]
        return [], meta
    if not tree:
        # GitHub API rate-limited or unavailable: the documented raw URL is fetched directly.
        meta["api_error"] = tree_error or "repository tree unavailable"
        meta["http_403_observed"] = "403" in str(tree_error)
        meta["health_status"] = "degraded_api_fallback_direct_raw_url"
        info_blob = {"size": 22_739_084}
    cid = "bmw-m4-competition-m-package"
    if ("github-coopercodes-bmwglb", cid) in existing_keys:
        meta["health_status"] = "ok_no_new_candidates"
        return [], meta
    info_lic = _licence_info_for("CC-BY-4.0")
    candidates = [{
        "source_id": "github-coopercodes-bmwglb", "source_repo": COOPERCODES_REPO,
        "source_branch": "main", "source_candidate_id": cid,
        "source_name": "BMW M4 Competition M Package", "brand": "BMW", "model": "M4 Competition",
        "year": None, "generation": None, "variant": "M Package", "country_hint": None,
        "is_real": True, "is_concept": False, "source_kind": "github_curated_real_vehicle_glb",
        "file_path": path,
        "download_url": v1.raw_url(COOPERCODES_REPO, "main", path),
        "download_url_fallbacks": [],
        "source_url": f"https://github.com/{COOPERCODES_REPO}/blob/main/{path}",
        "source_page": "https://github.com/coopercodes/bmwGLB",
        "original_source_url": "https://sketchfab.com/3d-models/bmw-m4-competition-m-package-5c0a2dafb1ad408d9fc9eeef9aee531b",
        "original_source_title": "BMW M4 Competition M Package",
        "author": "SR.T Performance", "author_url": "https://sketchfab.com/",
        "credit": "\"BMW M4 Competition M Package\" by SR.T Performance — Creative Commons Attribution 4.0",
        "license_raw": "CC Attribution 4.0", "license_id": "CC-BY-4.0", "license_group": "COMMERCIAL_ALLOWED",
        "licence": "CC-BY-4.0", "licence_info": info_lic, "licence_url": info_lic.get("licence_url"),
        "licence_evidence": ("coopercodes/bmwGLB README credits 'BMW M4 Competition M Package' by SR.T Performance "
                             "and declares Creative Commons Attribution (CC BY 4.0); repository README and Sketchfab "
                             "source URL are recorded evidence."),
        "authenticity_evidence": ("README identifies the file as 'BMW M4 Competition M Package' and links the Sketchfab "
                                  "work; file name and repo README identify the real production BMW M4 Competition."),
        "original_filename": path, "thumbnail_url": None,
        "size_hint_bytes": info_blob.get("size"), "file_exists_in_tree": True if tree else None,
        "year_basis": "not_stated", "markets": ["global"],
        "source_metadata": {"repository_file": path},
        "licence_evidence_date": now_iso()[:10],
    }]
    meta["candidates"] = 1
    if not str(meta.get("health_status") or "").startswith("degraded"):
        meta["health_status"] = "ok"
    return candidates, meta


def collect_raw_discovery(known: dict[str, tuple[str, str | None]], previous: list[dict[str, Any]],
                            staging_dir: Path | str | None, include_dynamic: bool = True,
                            max_dynamic_repos: int = 24, max_dynamic_candidates: int = 12) -> dict[str, Any]:
    candidates: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    # The bulk repositories are queried through their GitHub API/raw endpoints first; that
    # query is always logged, whether or not broader dynamic search also runs.
    query_log: list[dict[str, Any]] = [
        {"query": "bulk GitHub repository queries: pedrosoandre/carros (cars.json + assets), "
                   "vevalabs/openx-assets (latest release openx-assets-glb.zip), coopercodes/bmwGLB (tree + GLB)",
         "error": None, "repositories": [CARROS_REPO, OPENX_REPO, COOPERCODES_REPO]},
    ]
    dynamic_error: str | None = None
    carros, carros_meta = carros_bulk_candidates(known, previous)
    candidates.extend(carros)
    sources.append(carros_meta)
    openx, openx_meta = openx_release_candidates(known, previous, staging_dir)
    candidates.extend(openx)
    sources.append(openx_meta)
    coop, coop_meta = coopercodes_candidates(previous)
    candidates.extend(coop)
    sources.append(coop_meta)
    previous_repos = {str(r.get("source_repo") or "").lower() for r in previous if r.get("source_repo")}
    bulk_repos = {CARROS_REPO.lower(), OPENX_REPO.lower(), COOPERCODES_REPO.lower(),
                  "erfanmo77/gltf-research-scenes", "robdegeorge/octave", "yassinsolim/nordschleife-racer"}
    if include_dynamic:
        try:
            dyn, dyn_sources, dynamic_log = p3.dynamic_phase3_candidates(
                known, previous_repos | bulk_repos, max_repos=max_dynamic_repos,
                max_candidates=max_dynamic_candidates)
            candidates.extend(dyn)
            sources.extend(dyn_sources)
            query_log.extend(dynamic_log or [])
        except Exception as exc:  # noqa: BLE001
            dynamic_error = str(exc)
    for item in list(p3.BLOCKED_SOURCES) + PHASE4_EXTRA_BLOCKED:
        sources.append({
            "source_id": item["source_id"], "repo": item.get("url"), "url": item["url"],
            "kind": item["kind"], "health_status": item["status"], "errors": [item["reason"]],
            "http_403_observed": "403" in item["reason"], "treated_as_missing": False,
            "license_status": "not_applicable_or_unknown", "license_evidence": item["reason"],
            "candidates_found": 0, "acquired_models": 0, "rejected": 0,
            "checked_on": now_iso(),
            "rate_limit_policy": "source documented as blocked/deferred; never counted as missing coverage",
        })
    # Set acquired/found counts on bulk meta after candidates exist.
    for s in sources:
        sid = s.get("source_id")
        if sid in {"github-pedrosoandre-carros", "github-vevalabs-openx-assets", "github-coopercodes-bmwglb"}:
            s["candidates_found"] = sum(1 for c in candidates if c.get("source_id") == sid)
            s.setdefault("acquired_models", 0)
    meta = {
        "generated_on": now_iso(), "github_search_queries": query_log, "queries": query_log,
        "dynamic_error": dynamic_error,
        "bulk_carros_candidates": len(carros), "openx_release_candidates": len(openx),
        "curated_coopercodes_candidates": len(coop),
        "dynamic_candidates": len(candidates) - len(carros) - len(openx) - len(coop),
        "raw_candidates": len(candidates), "sources_checked": len(sources),
        "source_errors": [s for s in sources if s.get("errors")],
        "note": ("Phase 4 combines verified bulk libraries (pedrosoandre/carros 532-car CC BY library, "
                 "vevalabs/openx-assets release GLB archive, coopercodes/bmwGLB) with broader GitHub discovery "
                 "and documented blocked/deferred sources. No placeholder GLB is created."),
    }
    return {"meta": meta, "sources": sources, "candidates": candidates}


# --------------------------------------------------------------------------
# Phase 4 quality grade and record wrapper
# --------------------------------------------------------------------------
def phase4_quality_grade(record: dict[str, Any]) -> str:
    """A excellent, B good production-ready exterior, C usable with limitations, D poor/unsuitable."""
    checks = record.get("strict_complete_checks") if isinstance(record.get("strict_complete_checks"), dict) else {}
    metrics = record.get("bounding_box") if isinstance(record.get("bounding_box"), dict) else {}
    plausible = bool(metrics.get("plausible_car_size"))
    triangles = int(record.get("triangle_count") or 0)
    materials = int(record.get("material_count") or 0)
    textures = int(record.get("texture_count") or 0) + int(record.get("image_count") or 0)
    real = record.get("real_production_vehicle") is True
    cls = str(record.get("global_classification") or "")
    if checks:
        valid = bool(checks.get("glb_container_valid", False))
        if not valid or triangles <= 0:
            return "D"
        if real:
            if eng.all_checks_true(checks):
                qc = str(record.get("quality_class") or "")
                return "A" if qc == "A" else "B"
            return "C" if plausible and triangles >= 1000 else "D"
        # Generic/concept assets are usable only with limitations when they are an exterior-sized mesh.
        if plausible and triangles >= 1000 and (textures > 0 or materials >= 1):
            return "C"
        return "D"
    # Legacy records kept from earlier phases have no per-part strict checks: grade them by the
    # classification they were validated with, never inflating a partial or generic asset.
    if triangles <= 0:
        return "D"
    if real:
        if cls == "COMPLETE_REAL_VEHICLE":
            return "B"
        if cls == "PARTIAL_REAL_VEHICLE":
            return "C" if plausible or triangles >= 1000 else "D"
        return "D"
    if cls in {"GENERIC_VEHICLE", "CONCEPT_VEHICLE"}:
        return "C" if plausible and (triangles >= 1000 or textures > 0 or materials >= 1) else "D"
    return "D"


ORIGINAL_MAKE_RECORD = p3.make_record


def make_record(glb_bytes: bytes, glb: Any, cand: dict[str, Any], staging_path: Path,
                release_tag: str, used_asset_ids: set[str], used_vehicle_ids: set[str],
                used_filenames: set[str], conversion_status: str) -> dict[str, Any]:
    record = ORIGINAL_MAKE_RECORD(glb_bytes, glb, cand, staging_path, release_tag,
                                   used_asset_ids, used_vehicle_ids, used_filenames, conversion_status)
    record["asset_origin"] = PHASE4_ORIGIN
    record["phase"] = "phase4_mass_acquisition"
    record["publication_status"] = "acquired_release_asset"
    record["acquisition_source_family"] = (
        "bulk_archive_library" if cand.get("source_kind") == "github_bulk_real_vehicle_library" else
        "github_release_zip" if cand.get("source_kind") == "github_release_glb_archive" else
        "github_curated_repository" if cand.get("source_kind") == "github_curated_real_vehicle_glb" else
        "github_dynamic_discovery"
    )
    if cand.get("body_style"):
        record["body_style"] = cand["body_style"]
    if cand.get("vehicle_category"):
        record["vehicle_category"] = cand["vehicle_category"]
    if cand.get("markets"):
        record["markets"] = cand["markets"]
    for key in ("original_source_url", "original_source_title", "author_url",
                "paint_materials", "paint_textured", "paint_confidence",
                "archive_url", "archive_entry", "source_metadata", "download_url_fallbacks",
                "model_years"):
        if cand.get(key) is not None:
            record[key] = cand[key]
    record["source_metadata"] = cand.get("source_metadata") or {}
    record["file_exists_in_tree"] = cand.get("file_exists_in_tree")
    record["phase4_quality_grade"] = phase4_quality_grade(record)
    record["x_ray_ready"] = False
    return record


def build_index(records: list[dict[str, Any]]) -> dict[str, Any]:
    index = ORIGINAL_BUILD_INDEX(records)
    by_id = {str(r.get("vehicle_id")): r for r in records if r.get("vehicle_id")}
    p4_grades = {"A": 0, "B": 0, "C": 0, "D": 0}
    p4_real = 0
    p4_complete = 0
    p4_partial = 0
    for entry in index.get("vehicles") or []:
        if not isinstance(entry, dict):
            continue
        record = by_id.get(str(entry.get("vehicle_id")))
        if not record:
            continue
        grade = phase4_quality_grade(record)
        entry["phase4_quality_grade"] = grade
        entry["asset_origin"] = record.get("asset_origin")
        entry["acquisition_source_family"] = record.get("acquisition_source_family")
        p4_grades[grade] = p4_grades.get(grade, 0) + 1
        if record.get("real_production_vehicle") is True:
            p4_real += 1
            checks = record.get("strict_complete_checks")
            if isinstance(checks, dict) and checks:
                complete = eng.all_checks_true(checks)
            else:
                complete = record.get("global_classification") == "COMPLETE_REAL_VEHICLE"
            if complete:
                p4_complete += 1
            else:
                p4_partial += 1
    counts = index.setdefault("counts", {})
    counts.update({
        "phase4_quality_grade_A": p4_grades.get("A", 0),
        "phase4_quality_grade_B": p4_grades.get("B", 0),
        "phase4_quality_grade_C": p4_grades.get("C", 0),
        "phase4_quality_grade_D": p4_grades.get("D", 0),
        "real_complete_exterior": p4_complete,
        "real_partial_models": p4_partial,
    })
    index["generated_by"] = "07_TOOLS_AND_CONVERSION/Real_Vehicles/acquire_global_vehicles_phase4.py"
    index["note"] = ("Combined global real + generic/concept vehicle index for Phase 4. Viewer and Garage read this index. "
                     "X-Ray Ready stays false everywhere; x_ray_score and phase4_quality_grade are explicit evidence.")
    return index


def write_thumbnail_svg(record: dict[str, Any]) -> tuple[str | None, str | None]:
    """Generate a deterministic metadata-card SVG thumbnail (not a fake render)."""
    vehicle_id = str(record.get("vehicle_id") or "vehicle")
    safe = re.sub(r"[^a-z0-9-]+", "-", vehicle_id.lower()).strip("-") or "vehicle"
    path = THUMBNAILS / f"{safe}.svg"
    path.parent.mkdir(parents=True, exist_ok=True)
    brand = html.escape(str(record.get("brand") or "Unknown"))
    model = html.escape(str(record.get("model") or ""))
    year = html.escape(str(record.get("year") or record.get("model_years") or "year unknown"))
    grade = html.escape(str(record.get("phase4_quality_grade") or phase4_quality_grade(record)))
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
<text x="12" y="48" fill="#b2ebf2" font-family="Arial, sans-serif" font-size="12">{year} · {cls} · grade {grade}</text>
<text x="12" y="166" fill="#90a4ae" font-family="Arial, sans-serif" font-size="11">{triangles} triangles · {licence}</text>
</svg>
'''
    if not path.is_file() or path.read_text(encoding="utf-8") != svg:
        path.write_text(svg, encoding="utf-8")
    rel = path.relative_to(ROOT).as_posix()
    return rel, RAW_BRANCH_PREFIX + urllib.parse.quote(rel, safe="/")


def write_phase4_thumbnails(records: list[dict[str, Any]]) -> int:
    count = 0
    for r in records:
        if r.get("asset_origin") != PHASE4_ORIGIN:
            continue
        rel, url = write_thumbnail_svg(r)
        if rel:
            r["thumbnail_path"] = rel
            r["thumbnail_url"] = url
            r["thumbnail_status"] = "generated_metadata_card_svg"
            r["thumbnail_source"] = "deterministic metadata card (not a rendered image)"
            count += 1
    return count
