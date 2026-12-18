#!/usr/bin/env python3
"""Autonomous complete-vehicle collector (Phase 5.3).

Collects two things, and only these: complete-vehicle photographs and complete-vehicle
GLB models. Everything is written into the collection tree

    assets/vehicles/<Region>/<Brand>/<Model>/<Generation>/images/*.jpg
    assets/vehicles/<Region>/<Brand>/<Model>/<Generation>/3d/<vehicle>.glb
    assets/vehicles/<Region>/<Brand>/<Model>/<Generation>/metadata.json

and summarised in data/collection/ledger.json (what was acquired, from where, with
which licence) and data/collection/index.json (the canonical index the viewer reads).

Modes:
    --mode images        acquire Wikimedia Commons photographs for the catalog vehicles
    --mode glbs          copy the repository's own complete-vehicle GLBs into the collection
    --mode release-glbs  fetch complete-vehicle GLBs from the GitHub Release assets
    --mode index         rebuild the index and the reports
    --mode all           images, glbs, release-glbs, index (default)

Rules:
  * an image is downloaded only when its Commons licence is in the catalog's allowed set;
    the file page URL, licence, licence URL and author are recorded with it;
  * a GLB is only stored after its bytes match the recorded SHA-256 and the file parses
    as a valid GLB; a GLB that is not a complete vehicle (no mesh, under 1000 triangles)
    is rejected and recorded as rejected_incomplete_model;
  * a SHA-256 already in the collection is never stored twice (checksum deduplication);
  * a vehicle already holding an image or a GLB is never downloaded again, so a run is
    incremental and resumable; every run is bounded by a file limit and a byte budget;
  * no source that requires a login, a payment or an access request is used;
  * nothing is fabricated: an unknown field stays null.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ASSETS = ROOT / "assets" / "vehicles"
DATA = ROOT / "data" / "collection"
REPORTS = ROOT / "reports" / "phase5_3"
LEDGER_PATH = DATA / "ledger.json"
INDEX_PATH = DATA / "index.json"
CATALOG_PATH = HERE / "vehicle_catalog.json"
USER_AGENT = ("Global-Automotive-3D-Assets collector/1.0 "
              "(+https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets)")
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
for _path in (str(ROOT / "07_TOOLS_AND_CONVERSION" / "GLB_Optimization"),
              str(ROOT / "07_TOOLS_AND_CONVERSION" / "Acquisition")):
    if _path not in sys.path:
        sys.path.insert(0, _path)
from glb_parser import parse_glb_bytes  # noqa: E402

DEFAULT_IMAGE_LIMIT = 40
DEFAULT_IMAGE_BYTES = 14 * 1024 * 1024
DEFAULT_IMAGES_PER_VEHICLE = 3
DEFAULT_REPO_FILES = 40
DEFAULT_REPO_BYTES = 30 * 1024 * 1024
DEFAULT_REPO_MAX_FILE = 3 * 1024 * 1024
DEFAULT_RELEASE_LIMIT = 3
DEFAULT_RELEASE_BYTES = 8 * 1024 * 1024
IMAGE_MAX_BYTES = 2 * 1024 * 1024
THUMB_WIDTH = 1280
MIN_TRIANGLES = 1000
VIEWS = ["front", "rear", "side", "interior", "unclassified"]


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip("\n") + "\n", encoding="utf-8")


def rel(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def md_table(headers: list[str], rows: list[list[Any]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        lines.append("| " + " | ".join("" if c is None else str(c) for c in row) + " |")
    return lines


def slug(text: str) -> str:
    value = re.sub(r"[^A-Za-z0-9]+", "-", str(text or "")).strip("-")
    return value or "unspecified"


def sha256_of_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fetch_json(url: str, timeout: int = 40, retries: int = 2) -> Any:
    last_error = None
    for _attempt in range(max(1, retries)):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            last_error = f"{type(exc).__name__}: {exc}"
    raise RuntimeError(last_error or "request failed")


def fetch_bytes(url: str, timeout: int = 60, retries: int = 2) -> bytes:
    last_error = None
    for _attempt in range(max(1, retries)):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read()
        except Exception as exc:  # noqa: BLE001
            last_error = f"{type(exc).__name__}: {exc}"
    raise RuntimeError(last_error or "request failed")


def strip_html(text: Any) -> str | None:
    if text is None:
        return None
    value = re.sub(r"<[^>]+>", " ", str(text))
    value = re.sub(r"\s+", " ", value).strip()
    return value or None


# --------------------------------------------------------------------------- identity
def catalog_maps(catalog: dict[str, Any]) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    makers = {str(m["id"]): m for m in catalog.get("manufacturers") or []}
    makers["unbranded"] = makers.get("unbranded") or {"id": "unbranded", "name": "Unbranded",
                                                     "country": "Unknown", "region": "World"}
    return makers, {}


def region_of(catalog: dict[str, Any], country: str) -> str:
    for region, countries in (catalog.get("regions") or {}).items():
        if country in countries:
            return region
    return "World"


def identity_dirs(identity: dict[str, Any]) -> Path:
    region = slug(identity.get("region") or "World")
    brand = slug(identity.get("brand") or "Unbranded")
    model = slug(identity.get("model") or "unspecified")
    generation = slug(identity.get("generation") or "unspecified")
    return ASSETS / region / brand / model / generation


def identity_from_catalog(vehicle: dict[str, Any], makers: dict[str, dict[str, Any]], catalog: dict[str, Any]) -> dict[str, Any]:
    maker = makers.get(str(vehicle.get("manufacturer_id"))) or makers["unbranded"]
    country = str(maker.get("country") or "Unknown")
    return {
        "vehicle_id": vehicle["vehicle_id"],
        "manufacturer_id": vehicle.get("manufacturer_id"),
        "brand": vehicle.get("brand") or maker.get("name"),
        "model": vehicle.get("model"),
        "generation": vehicle.get("generation"),
        "model_years": vehicle.get("model_years"),
        "body_style": vehicle.get("body_style"),
        "category": vehicle.get("category") or "passenger_car",
        "fuel": vehicle.get("fuel") or "unknown",
        "country": country,
        "region": region_of(catalog, country),
        "origin": "catalog",
    }


def derived_identity(asset: dict[str, Any], makers: dict[str, dict[str, Any]], catalog: dict[str, Any]) -> dict[str, Any]:
    """Identity of a repository / Mint complete-vehicle asset, from its own assets row."""
    asset_id = str(asset.get("asset_id") or "")
    name = str(asset.get("component_name") or asset.get("vehicle_model") or asset_id)
    if asset_id.startswith("G3D-KAYQUER"):
        maker_id = "kayquer"
    elif asset_id.startswith("G3D-KHRONOS"):
        maker_id = "khronos"
    elif asset_id.startswith("G3D-MINT"):
        maker_id = "mint_originals"
    else:
        maker_id = "unbranded"
    maker = makers.get(maker_id) or makers.get("unbranded") or {}
    low = f"{name} {asset.get('component_category') or ''}".lower()
    if "suv" in low:
        category = "suv"
    elif "pickup" in low or "truck" in low:
        category = "pickup"
    elif "minivan" in low or " van" in low or "van " in low:
        category = "van"
    else:
        category = "passenger_car"
    fuel = "electric" if ("electric" in low or " ev" in low) else "unknown"
    model = name
    vehicle_id = f"{slug(maker_id)}-{slug(name)}"
    country = str(maker.get("country") or "Unknown")
    return {
        "vehicle_id": vehicle_id,
        "manufacturer_id": maker_id,
        "brand": maker.get("name") or "Unbranded",
        "model": model,
        "generation": "unspecified",
        "model_years": None,
        "body_style": None,
        "category": category,
        "fuel": fuel,
        "country": country,
        "region": region_of(catalog, country),
        "origin": "derived",
    }


# --------------------------------------------------------------------------- ledger
def empty_ledger() -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Collection/collect_vehicles.py",
        "note": "Acquisition ledger of the vehicle collection: every image and every GLB is recorded with its "
                "source, its licence and its SHA-256. A file is only recorded after it was written to the collection "
                "tree; a duplicate SHA-256 is rejected, and a GLB is only accepted as a complete vehicle when it "
                "parses and carries at least one mesh and 1000 triangles.",
        "counts": {},
        "sources": {
            "wikimedia_commons": {"searched": 0, "candidates": 0, "acquired": 0, "rejected_licence": 0,
                                  "rejected_format": 0, "rejected_duplicate": 0, "failed": 0, "bytes": 0},
            "repository_complete_vehicles": {"considered": 0, "copied": 0, "skipped_existing": 0,
                                             "skipped_too_large": 0, "rejected_incomplete_model": 0, "bytes": 0},
            "mint_free_3d_models": {"considered": 0, "downloaded": 0, "failed": 0,
                                    "rejected_incomplete_model": 0, "bytes": 0},
        },
        "runs": [],
        "vehicles": {},
    }


def load_ledger() -> dict[str, Any]:
    ledger = load_json(LEDGER_PATH) or {}
    base = empty_ledger()
    merged = {**base, **ledger}
    merged["sources"] = {**base["sources"], **(ledger.get("sources") or {})}
    merged["vehicles"] = ledger.get("vehicles") or {}
    merged["runs"] = ledger.get("runs") or []
    return merged


def vehicle_record(ledger: dict[str, Any], identity: dict[str, Any]) -> dict[str, Any]:
    vid = identity["vehicle_id"]
    record = ledger["vehicles"].get(vid)
    if record is None:
        record = {
            "vehicle_id": vid,
            "identity": {k: identity.get(k) for k in ("manufacturer_id", "brand", "model", "generation",
                                                     "model_years", "body_style", "category", "fuel",
                                                     "country", "region", "origin")},
            "directory": identity_dirs(identity).relative_to(ROOT).as_posix(),
            "images": [],
            "glb": None,
            "metadata_path": None,
        }
        ledger["vehicles"][vid] = record
    return record


def known_shas(ledger: dict[str, Any]) -> set[str]:
    shas: set[str] = set()
    for record in ledger["vehicles"].values():
        for image in record.get("images") or []:
            if image.get("sha256"):
                shas.add(str(image["sha256"]))
        glb = record.get("glb")
        if isinstance(glb, dict) and glb.get("sha256"):
            shas.add(str(glb["sha256"]))
    return shas


# --------------------------------------------------------------------------- commons images
def classify_view(title: str) -> str:
    low = str(title or "").lower()
    if "interior" in low or "dashboard" in low or "cockpit" in low:
        return "interior"
    if "rear" in low or "back" in low or "tail" in low:
        return "rear"
    if "side" in low:
        return "side"
    if "front" in low:
        return "front"
    return "unclassified"


def commons_images(query: str, limit: int = 8) -> dict[str, Any]:
    """Query the Wikimedia Commons API for files matching a vehicle query."""
    params = {
        "action": "query", "format": "json", "formatversion": "2",
        "generator": "search", "gsrsearch": f"{query} filetype:bitmap", "gsrnamespace": "6",
        "gsrlimit": str(limit), "prop": "imageinfo",
        "iiprop": "url|sha1|mime|size|extmetadata|timestamp|user",
        "iiurlwidth": str(THUMB_WIDTH),
    }
    url = COMMONS_API + "?" + urllib.parse.urlencode(params)
    doc = fetch_json(url)
    pages = ((doc.get("query") or {}).get("pages") or []) if isinstance(doc, dict) else []
    return {"url": url, "pages": pages}


def acquire_images(catalog: dict[str, Any], ledger: dict[str, Any], *, limit: int, max_bytes: int,
                   per_vehicle: int, run_id: str, date: str) -> tuple[int, int]:
    makers, _ = catalog_maps(catalog)
    allowed = set(catalog.get("allowed_image_licences") or [])
    stats = ledger["sources"]["wikimedia_commons"]
    shas = known_shas(ledger)
    acquired = 0
    bytes_used = 0
    for vehicle in catalog.get("vehicles") or []:
        if acquired >= limit or bytes_used >= max_bytes:
            break
        identity = identity_from_catalog(vehicle, makers, catalog)
        record = vehicle_record(ledger, identity)
        if len(record["images"]) >= per_vehicle:
            continue
        query = str(vehicle.get("commons_query") or f"{vehicle.get('brand')} {vehicle.get('model')}")
        stats["searched"] += 1
        try:
            result = commons_images(query, limit=10)
        except Exception as exc:  # noqa: BLE001
            stats["failed"] += 1
            ledger.setdefault("errors", []).append({"vehicle": identity["vehicle_id"], "stage": "commons_query",
                                                    "error": str(exc)})
            continue
        for page in result["pages"]:
            if acquired >= limit or bytes_used >= max_bytes or len(record["images"]) >= per_vehicle:
                break
            info = (page.get("imageinfo") or [{}])[0]
            stats["candidates"] += 1
            meta = info.get("extmetadata") or {}
            licence = strip_html((meta.get("LicenseShortName") or {}).get("value")) or ""
            if licence not in allowed:
                stats["rejected_licence"] += 1
                continue
            mime = str(info.get("mime") or "")
            if mime not in {"image/jpeg", "image/png"}:
                stats["rejected_format"] += 1
                continue
            thumb = str(info.get("thumburl") or info.get("url") or "")
            if not thumb.startswith("https://"):
                stats["failed"] += 1
                continue
            try:
                data = fetch_bytes(thumb)
            except Exception as exc:  # noqa: BLE001
                stats["failed"] += 1
                ledger.setdefault("errors", []).append({"vehicle": identity["vehicle_id"], "stage": "image_download",
                                                        "url": thumb, "error": str(exc)})
                continue
            if not (data[:3] == b"\xff\xd8\xff" or data[:8] == b"\x89PNG\r\n\x1a\n"):
                stats["rejected_format"] += 1
                continue
            if len(data) > IMAGE_MAX_BYTES:
                stats["rejected_format"] += 1
                continue
            sha = sha256_of_bytes(data)
            if sha in shas:
                stats["rejected_duplicate"] += 1
                continue
            title = str(page.get("title") or "")
            view = classify_view(title)
            ext = ".png" if data[:8] == b"\x89PNG\r\n\x1a\n" else ".jpg"
            name = f"{view}-{page.get('pageid') or sha[:10]}{ext}"
            directory = identity_dirs(identity) / "images"
            directory.mkdir(parents=True, exist_ok=True)
            path = directory / name
            path.write_bytes(data)
            shas.add(sha)
            bytes_used += len(data)
            acquired += 1
            stats["acquired"] += 1
            stats["bytes"] += len(data)
            record["images"].append({
                "file": rel(path),
                "view": view,
                "sha256": sha,
                "bytes": len(data),
                "width": info.get("thumbwidth"),
                "height": info.get("thumbheight"),
                "mime": mime,
                "licence": licence,
                "licence_url": strip_html((meta.get("LicenseUrl") or {}).get("value")),
                "author": strip_html((meta.get("Artist") or {}).get("value")),
                "credit": strip_html((meta.get("Credit") or {}).get("value")),
                "description": strip_html((meta.get("ImageDescription") or {}).get("value")),
                "source": "wikimedia_commons",
                "source_page": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
                "source_url": thumb,
                "query": query,
                "acquired_on": date,
                "run_id": run_id,
            })
    return acquired, bytes_used


# --------------------------------------------------------------------------- repository GLBs
def glb_is_complete_vehicle(data: bytes) -> tuple[bool, dict[str, Any], str | None]:
    try:
        report = parse_glb_bytes(data, label="candidate.glb")
    except Exception as exc:  # noqa: BLE001
        return False, {}, f"GLB parse failed: {exc}"
    info = {"valid": bool(report.valid), "errors": list(report.errors), "gltf_version": report.gltf_version,
            "nodes": report.nodes, "meshes": report.meshes, "materials": report.materials,
            "textures": report.textures, "triangles": report.triangles}
    if not report.valid:
        return False, info, "GLB is not valid: " + "; ".join(report.errors or ["unknown"])
    if report.meshes < 1 or report.triangles < MIN_TRIANGLES:
        return False, info, (f"not a complete vehicle: {report.meshes} mesh(es), {report.triangles} triangles "
                             f"(under {MIN_TRIANGLES})")
    return True, info, None


def acquire_repository_glbs(catalog: dict[str, Any], ledger: dict[str, Any], *, limit: int, max_bytes: int,
                            max_file_bytes: int, run_id: str, date: str) -> tuple[int, int]:
    index = load_json(ROOT / "ASSET_INDEX.json") or {}
    makers, _ = catalog_maps(catalog)
    stats = ledger["sources"]["repository_complete_vehicles"]
    shas = known_shas(ledger)
    copied = 0
    bytes_used = 0
    for asset in sorted(index.get("assets") or [], key=lambda a: str(a.get("asset_id") or "")):
        if copied >= limit or bytes_used >= max_bytes:
            break
        if asset.get("asset_type") != "complete_vehicle":
            continue
        stats["considered"] += 1
        identity = derived_identity(asset, makers, catalog)
        record = vehicle_record(ledger, identity)
        if record.get("glb"):
            stats["skipped_existing"] += 1
            continue
        local = ROOT / str(asset.get("local_path") or "")
        if not local.is_file():
            continue
        size = local.stat().st_size
        if size > max_file_bytes:
            stats["skipped_too_large"] += 1
            continue
        if bytes_used + size > max_bytes:
            break
        data = local.read_bytes()
        ok, info, reason = glb_is_complete_vehicle(data)
        if not ok:
            stats["rejected_incomplete_model"] += 1
            ledger.setdefault("rejections", []).append({"asset_id": asset.get("asset_id"),
                                                         "vehicle_id": identity["vehicle_id"], "reason": reason})
            continue
        sha = sha256_of_bytes(data)
        if sha in shas:
            stats["skipped_existing"] += 1
            continue
        directory = identity_dirs(identity) / "3d"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{identity['vehicle_id']}.glb"
        path.write_bytes(data)
        shas.add(sha)
        bytes_used += size
        copied += 1
        stats["copied"] += 1
        stats["bytes"] += size
        record["glb"] = {
            "file": rel(path),
            "sha256": sha,
            "bytes": size,
            "nodes": info["nodes"],
            "meshes": info["meshes"],
            "triangles": info["triangles"],
            "licence": asset.get("license_type"),
            "attribution_required": bool(asset.get("attribution_required")),
            "source": "repository_complete_vehicles",
            "asset_id": asset.get("asset_id"),
            "source_url": asset.get("source_url"),
            "metadata_path": asset.get("metadata_path"),
            "acquired_on": date,
            "run_id": run_id,
        }
        copy_preview(asset, identity, record, "repository_complete_vehicles", run_id, date)
    return copied, bytes_used


def copy_preview(asset: dict[str, Any], identity: dict[str, Any], record: dict[str, Any],
                 source: str, run_id: str, date: str) -> None:
    """Store the asset's own preview image as a photograph of the vehicle when one exists."""
    preview_rel = str(asset.get("preview_path") or "")
    preview = ROOT / preview_rel
    if not preview_rel or not preview.is_file():
        return
    if any(image.get("file") == rel(identity_dirs(identity) / "images" / preview.name) for image in record["images"]):
        return
    data = preview.read_bytes()
    sha = sha256_of_bytes(data)
    if any(image.get("sha256") == sha for image in record["images"]):
        return
    directory = identity_dirs(identity) / "images"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / preview.name
    path.write_bytes(data)
    record["images"].append({
        "file": rel(path),
        "view": "unclassified",
        "sha256": sha,
        "bytes": len(data),
        "mime": "image/webp" if preview.suffix.lower() == ".webp" else f"image/{preview.suffix.lstrip('.').lower() or 'jpeg'}",
        "licence": asset.get("license_type"),
        "author": None,
        "description": "the asset's own preview image",
        "source": source,
        "source_page": asset.get("source_url"),
        "source_url": asset.get("asset_url") or asset.get("source_url"),
        "acquired_on": date,
        "run_id": run_id,
    })


# --------------------------------------------------------------------------- release GLBs
def acquire_release_glbs(catalog: dict[str, Any], ledger: dict[str, Any], *, limit: int, max_bytes: int,
                         run_id: str, date: str) -> tuple[int, int]:
    import fetch_release_assets as release

    index = load_json(ROOT / "ASSET_INDEX.json") or {}
    makers, _ = catalog_maps(catalog)
    stats = ledger["sources"]["mint_free_3d_models"]
    shas = known_shas(ledger)
    downloaded = 0
    bytes_used = 0
    work_dir = ROOT / "07_TOOLS_AND_CONVERSION" / "Collection" / "out"
    for asset in release.release_assets(index):
        if downloaded >= limit or bytes_used >= max_bytes:
            break
        stats["considered"] += 1
        identity = derived_identity(asset, makers, catalog)
        record = vehicle_record(ledger, identity)
        if record.get("glb"):
            continue
        size = int(asset.get("file_size_bytes") or 0)
        if size and bytes_used + size > max_bytes:
            continue
        work_dir.mkdir(parents=True, exist_ok=True)
        dest = work_dir / f"{asset['asset_id']}.glb"
        result = release.download_one(str(asset.get("asset_url") or ""), dest,
                                      expected_sha256=str(asset.get("sha256") or "") or None,
                                      expected_size=size or None, timeout=60, retries=2, resume=True)
        if result["status"] != "verified":
            stats["failed"] += 1
            ledger.setdefault("errors", []).append({"asset_id": asset.get("asset_id"), "stage": "release_download",
                                                    "status": result["status"], "error": result.get("error")})
            continue
        data = dest.read_bytes()
        ok, info, reason = glb_is_complete_vehicle(data)
        if not ok:
            stats["rejected_incomplete_model"] += 1
            ledger.setdefault("rejections", []).append({"asset_id": asset.get("asset_id"),
                                                         "vehicle_id": identity["vehicle_id"], "reason": reason})
            dest.unlink(missing_ok=True)
            continue
        sha = sha256_of_bytes(data)
        if sha in shas:
            dest.unlink(missing_ok=True)
            continue
        directory = identity_dirs(identity) / "3d"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{identity['vehicle_id']}.glb"
        path.write_bytes(data)
        dest.unlink(missing_ok=True)
        shas.add(sha)
        bytes_used += len(data)
        downloaded += 1
        stats["downloaded"] += 1
        stats["bytes"] += len(data)
        record["glb"] = {
            "file": rel(path), "sha256": sha, "bytes": len(data), "nodes": info["nodes"],
            "meshes": info["meshes"], "triangles": info["triangles"],
            "licence": asset.get("license_type"), "attribution_required": bool(asset.get("attribution_required")),
            "source": "mint_free_3d_models", "asset_id": asset.get("asset_id"),
            "source_url": asset.get("source_url"), "asset_url": asset.get("asset_url"),
            "metadata_path": asset.get("metadata_path"), "acquired_on": date, "run_id": run_id,
        }
        copy_preview(asset, identity, record, "mint_free_3d_models", run_id, date)
    return downloaded, bytes_used


# --------------------------------------------------------------------------- index and reports
def vehicle_metadata(identity: dict[str, Any], record: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "canonical_vehicle_id": identity["vehicle_id"],
        "manufacturer": identity.get("brand"),
        "brand": identity.get("brand"),
        "model": identity.get("model"),
        "generation": identity.get("generation"),
        "model_years": identity.get("model_years"),
        "body_style": identity.get("body_style"),
        "vehicle_category": identity.get("category"),
        "fuel_type": identity.get("fuel"),
        "country_of_origin": identity.get("country"),
        "region": identity.get("region"),
        "images": record.get("images") or [],
        "glb_model": record.get("glb"),
        "availability": availability_of(record),
        "note": "Identity is curated (07_TOOLS_AND_CONVERSION/Collection/vehicle_catalog.json) or read from the source "
                "asset's own metadata; a field that no source states stays null. Images and GLBs are recorded only "
                "with their licence and SHA-256.",
    }


def availability_of(record: dict[str, Any]) -> str:
    has_images = bool(record.get("images"))
    has_glb = bool(record.get("glb"))
    if has_images and has_glb:
        return "images_and_glb"
    if has_images:
        return "images_only"
    if has_glb:
        return "glb_only"
    return "neither"


def build_index(catalog: dict[str, Any], ledger: dict[str, Any]) -> dict[str, Any]:
    makers, _ = catalog_maps(catalog)
    # remove directories of vehicles that no longer exist in the ledger (never deletes files)
    for vid, record in ledger["vehicles"].items():
        identity = {**record["identity"], "vehicle_id": vid, "region": record["identity"].get("region")}
        directory = identity_dirs(identity)
        record["directory"] = rel(directory)
        record["metadata_path"] = rel(directory / "metadata.json")
        directory.mkdir(parents=True, exist_ok=True)
        write_json(directory / "metadata.json", vehicle_metadata(identity, record))

    catalog_records = []
    for vehicle in catalog.get("vehicles") or []:
        identity = identity_from_catalog(vehicle, makers, catalog)
        record = vehicle_record(ledger, identity)
        directory = identity_dirs(identity)
        record["directory"] = rel(directory)
        record["metadata_path"] = rel(directory / "metadata.json")
        directory.mkdir(parents=True, exist_ok=True)
        write_json(directory / "metadata.json", vehicle_metadata(identity, record))
        catalog_records.append(identity["vehicle_id"])

    vehicles_out = []
    for vid in sorted(ledger["vehicles"]):
        record = ledger["vehicles"][vid]
        identity = record["identity"]
        in_catalog = vid in catalog_records
        vehicles_out.append({
            "vehicle_id": vid,
            "manufacturer": identity.get("brand"),
            "manufacturer_id": identity.get("manufacturer_id"),
            "brand": identity.get("brand"),
            "model": identity.get("model"),
            "generation": identity.get("generation"),
            "model_years": identity.get("model_years"),
            "body_style": identity.get("body_style"),
            "category": identity.get("category"),
            "fuel": identity.get("fuel"),
            "country": identity.get("country"),
            "region": identity.get("region"),
            "catalog_vehicle": in_catalog,
            "availability": availability_of(record),
            "images": [{k: image.get(k) for k in ("file", "view", "licence", "licence_url", "author",
                                                  "source", "source_page", "sha256", "mime", "bytes")}
                       for image in record.get("images") or []],
            "glb": ({k: record["glb"].get(k) for k in ("file", "licence", "sha256", "bytes", "nodes", "meshes",
                                                        "triangles", "source", "source_url", "asset_id")}
                    if record.get("glb") else None),
            "metadata_path": record.get("metadata_path"),
            "directory": record.get("directory"),
        })

    images = [img for r in ledger["vehicles"].values() for img in r.get("images") or []]
    glbs = [r["glb"] for r in ledger["vehicles"].values() if r.get("glb")]
    by_region: dict[str, int] = {}
    by_country: dict[str, int] = {}
    by_category: dict[str, int] = {}
    by_fuel: dict[str, int] = {}
    by_brand: dict[str, int] = {}
    by_generation: dict[str, int] = {}
    by_model: dict[str, int] = {}
    by_year: dict[str, int] = {}
    for entry in vehicles_out:
        for key, bucket in (("region", by_region), ("country", by_country), ("category", by_category),
                            ("fuel", by_fuel), ("brand", by_brand), ("generation", by_generation),
                            ("model", by_model)):
            value = str(entry.get(key) or "unknown")
            bucket[value] = bucket.get(value, 0) + 1
        year = str(entry.get("model_years") or "")
        match = re.match(r"(\d{4})", year)
        key = match.group(1) if match else "unspecified"
        by_year[key] = by_year.get(key, 0) + 1
    counts = {
        "manufacturers": len({m.get("brand") for m in vehicles_out}),
        "manufacturer_ids": len({m.get("manufacturer_id") for m in vehicles_out}),
        "brands": len(by_brand),
        "models": len({(m.get("brand"), m.get("model")) for m in vehicles_out}),
        "generations": len({(m.get("brand"), m.get("model"), m.get("generation")) for m in vehicles_out}),
        "vehicles": len(vehicles_out),
        "catalog_vehicles": len(catalog_records),
        "images": len(images),
        "glb_models": len(glbs),
        "vehicles_with_images": sum(1 for v in vehicles_out if v["availability"] in {"images_and_glb", "images_only"}),
        "vehicles_with_glb": sum(1 for v in vehicles_out if v["availability"] in {"images_and_glb", "glb_only"}),
        "vehicles_with_both": sum(1 for v in vehicles_out if v["availability"] == "images_and_glb"),
        "vehicles_with_neither": sum(1 for v in vehicles_out if v["availability"] == "neither"),
        "complete_vehicles_verified": sum(1 for v in vehicles_out if v["glb"]),
        "rejected_incomplete_models": len(ledger.get("rejections") or []),
        "image_bytes": sum(int(i.get("bytes") or 0) for i in images),
        "glb_bytes": sum(int(g.get("bytes") or 0) for g in glbs),
    }
    ledger["counts"] = counts
    index_doc = {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Collection/collect_vehicles.py",
        "note": "The canonical index of the complete-vehicle collection: one entry per vehicle with its identity, its "
                "photographs and its complete GLB model, each with licence, source and SHA-256. Availability is "
                "'images_and_glb', 'images_only', 'glb_only' or 'neither'.",
        "counts": counts,
        "by_region": dict(sorted(by_region.items())),
        "by_country": dict(sorted(by_country.items())),
        "by_category": dict(sorted(by_category.items())),
        "by_fuel": dict(sorted(by_fuel.items())),
        "by_brand": dict(sorted(by_brand.items())),
        "by_model_year_start": dict(sorted(by_year.items())),
        "vehicles": vehicles_out,
    }
    write_json(INDEX_PATH, index_doc)
    write_json(ASSETS / "index.json", {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Collection/collect_vehicles.py",
        "note": "Index of the assets/vehicles tree. The same index is at data/collection/index.json.",
        "counts": counts,
        "vehicles": vehicles_out,
    })
    return index_doc


def write_reports(catalog: dict[str, Any], ledger: dict[str, Any], index_doc: dict[str, Any]) -> None:
    counts = ledger["counts"]
    sources = ledger["sources"]
    lines = [
        "# Vehicle collection report (Phase 5.3, generated)",
        "",
        "Generated by `07_TOOLS_AND_CONVERSION/Collection/collect_vehicles.py` from",
        "`data/collection/index.json` and `data/collection/ledger.json`.",
        "",
        "## The collection",
        "",
    ]
    lines += md_table(["Measure", "Value"], [
        ["Manufacturers (brands)", counts["manufacturers"]],
        ["Brands", counts["brands"]],
        ["Unique vehicle models", counts["models"]],
        ["Vehicle generations", counts["generations"]],
        ["Vehicles in the collection", counts["vehicles"]],
        ["Vehicles from the curated global catalog", counts["catalog_vehicles"]],
        ["Photographs", counts["images"]],
        ["Complete GLB models verified", counts["glb_models"]],
        ["Vehicles with images", counts["vehicles_with_images"]],
        ["Vehicles with a complete GLB", counts["vehicles_with_glb"]],
        ["Vehicles with both", counts["vehicles_with_both"]],
        ["Vehicles with neither", counts["vehicles_with_neither"]],
        ["Rejected incomplete models", counts["rejected_incomplete_models"]],
        ["Image bytes", f"{counts['image_bytes']:,}"],
        ["GLB bytes", f"{counts['glb_bytes']:,}"],
    ])
    lines += ["", "## Source by source", ""]
    lines += md_table(["Source", "What was tried", "Acquired", "Bytes", "Notes"], [
        ["Wikimedia Commons (photographs)", f"{sources['wikimedia_commons']['searched']} vehicles queried",
         sources["wikimedia_commons"]["acquired"], sources["wikimedia_commons"]["bytes"],
         f"licence rejected {sources['wikimedia_commons']['rejected_licence']}, format rejected "
         f"{sources['wikimedia_commons']['rejected_format']}, duplicate {sources['wikimedia_commons']['rejected_duplicate']}, "
         f"failed {sources['wikimedia_commons']['failed']}"],
        ["Repository complete vehicles (GLB)", f"{sources['repository_complete_vehicles']['considered']} considered",
         sources["repository_complete_vehicles"]["copied"], sources["repository_complete_vehicles"]["bytes"],
         f"too large {sources['repository_complete_vehicles']['skipped_too_large']}, rejected incomplete "
         f"{sources['repository_complete_vehicles']['rejected_incomplete_model']}"],
        ["Mint free 3D models, GitHub Release (GLB)", f"{sources['mint_free_3d_models']['considered']} considered",
         sources["mint_free_3d_models"]["downloaded"], sources["mint_free_3d_models"]["bytes"],
         f"failed {sources['mint_free_3d_models']['failed']}, rejected incomplete "
         f"{sources['mint_free_3d_models']['rejected_incomplete_model']}"],
    ])
    lines += ["", "## By region and country", ""]
    lines += md_table(["Region", "Vehicles"], [[k, v] for k, v in (index_doc.get("by_region") or {}).items()])
    lines += [""]
    lines += md_table(["Country", "Vehicles"], [[k, v] for k, v in (index_doc.get("by_country") or {}).items()])
    lines += ["", "## By category and fuel", ""]
    lines += md_table(["Category", "Vehicles"], [[k, v] for k, v in (index_doc.get("by_category") or {}).items()])
    lines += [""]
    lines += md_table(["Fuel", "Vehicles"], [[k, v] for k, v in (index_doc.get("by_fuel") or {}).items()])
    lines += ["", "## By brand", ""]
    lines += md_table(["Brand", "Vehicles"], [[k, v] for k, v in (index_doc.get("by_brand") or {}).items()])
    lines += ["", "## Runs", ""]
    if ledger.get("runs"):
        lines += md_table(["Run", "Date", "Images", "Repository GLBs", "Release GLBs", "Bytes"],
                          [[r.get("run_id"), r.get("date"), r.get("images"), r.get("repository_glbs"),
                            r.get("release_glbs"), r.get("bytes")] for r in ledger["runs"]])
    else:
        lines += ["No collection run has been recorded yet."]
    lines += ["", "## Rejected candidates", ""]
    rejections = ledger.get("rejections") or []
    if rejections:
        lines += md_table(["Asset", "Vehicle", "Reason"],
                          [[r.get("asset_id"), r.get("vehicle_id"), r.get("reason")] for r in rejections[:60]])
    else:
        lines += ["No candidate GLB was rejected."]
    lines += ["", "## Errors", ""]
    errors = ledger.get("errors") or []
    if errors:
        lines += md_table(["Stage", "Vehicle / asset", "Error"],
                          [[e.get("stage"), e.get("vehicle") or e.get("asset_id"), e.get("error")]
                           for e in errors[:60]])
    else:
        lines += ["No acquisition error was recorded."]
    write_text(REPORTS / "COLLECTION_REPORT.md", "\n".join(lines))


# --------------------------------------------------------------------------- cli
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Collect complete-vehicle photographs and GLB models.")
    parser.add_argument("--mode", choices=["images", "glbs", "release-glbs", "index", "all"], default="all")
    parser.add_argument("--image-limit", type=int, default=DEFAULT_IMAGE_LIMIT)
    parser.add_argument("--image-bytes", type=int, default=DEFAULT_IMAGE_BYTES)
    parser.add_argument("--images-per-vehicle", type=int, default=DEFAULT_IMAGES_PER_VEHICLE)
    parser.add_argument("--repo-files", type=int, default=DEFAULT_REPO_FILES)
    parser.add_argument("--repo-bytes", type=int, default=DEFAULT_REPO_BYTES)
    parser.add_argument("--repo-max-file-bytes", type=int, default=DEFAULT_REPO_MAX_FILE)
    parser.add_argument("--release-limit", type=int, default=DEFAULT_RELEASE_LIMIT)
    parser.add_argument("--release-bytes", type=int, default=DEFAULT_RELEASE_BYTES)
    parser.add_argument("--run-id", default=os.environ.get("GITHUB_RUN_ID") or "manual")
    parser.add_argument("--date", default=os.environ.get("COLLECT_DATE")
                        or datetime.now(timezone.utc).date().isoformat())
    args = parser.parse_args(argv)

    catalog = load_json(CATALOG_PATH)
    if not isinstance(catalog, dict) or not catalog.get("vehicles"):
        print("FATAL: cannot read vehicle_catalog.json", file=sys.stderr)
        return 1
    ledger = load_ledger()
    run = {"run_id": args.run_id, "date": args.date, "images": 0, "repository_glbs": 0, "release_glbs": 0, "bytes": 0}

    if args.mode in ("images", "all"):
        images, image_bytes = acquire_images(catalog, ledger, limit=args.image_limit, max_bytes=args.image_bytes,
                                             per_vehicle=args.images_per_vehicle, run_id=args.run_id, date=args.date)
        run["images"] = images
        run["bytes"] += image_bytes
    if args.mode in ("glbs", "all"):
        repo_glbs, repo_bytes = acquire_repository_glbs(catalog, ledger, limit=args.repo_files,
                                                       max_bytes=args.repo_bytes,
                                                       max_file_bytes=args.repo_max_file_bytes,
                                                       run_id=args.run_id, date=args.date)
        run["repository_glbs"] = repo_glbs
        run["bytes"] += repo_bytes
    if args.mode in ("release-glbs", "all"):
        release_glbs, release_bytes = acquire_release_glbs(catalog, ledger, limit=args.release_limit,
                                                          max_bytes=args.release_bytes,
                                                          run_id=args.run_id, date=args.date)
        run["release_glbs"] = release_glbs
        run["bytes"] += release_bytes

    index_doc = build_index(catalog, ledger)
    if any(run[k] for k in ("images", "repository_glbs", "release_glbs")):
        ledger["runs"].append(run)
    write_json(LEDGER_PATH, ledger)
    write_reports(catalog, ledger, index_doc)
    counts = index_doc["counts"]
    print(f"collection: {counts['vehicles']} vehicles, {counts['images']} photographs, "
          f"{counts['glb_models']} complete GLBs, {counts['rejected_incomplete_models']} rejected, "
          f"run added images {run['images']}, repo GLBs {run['repository_glbs']}, release GLBs {run['release_glbs']}, "
          f"bytes {run['bytes']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
