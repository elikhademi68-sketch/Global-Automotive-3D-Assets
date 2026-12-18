#!/usr/bin/env python3
"""Acquire automotive component assets from the approved sources in acquisition_plan.json.

For every candidate the pipeline:
  1. verifies the licence recorded in the plan is a redistribution-permitted one
     (CC0 1.0, CC BY 4.0, CC BY-SA 4.0, Public-Domain, MIT, Apache-2.0);
  2. downloads the file (and the preview image) over plain https, never
     bypassing a login, payment or access control;
  3. identifies the real format from the bytes (not the extension), parses the
     GLB container, converts eligible mesh formats (STL/OBJ/PLY/OFF/DAE) to
     GLB with trimesh when it is installed, keeping the original file, and
     packs a published .gltf bundle (.gltf + .bin + textures) into one
     self-contained GLB with Acquisition/gltf_to_glb.py (the polyhaven_model
     source kind) so no loose file is left in the asset folder;
  4. deduplicates by SHA-256 against every asset already in the repository and
     against the rest of the same run;
  5. writes the asset folder (asset, preview, metadata.json, attribution text)
     under 03_GENERIC_AUTOMOTIVE_COMPONENTS/<Category>/;
  6. regenerates 06_METADATA/Components/component_taxonomy.json,
     03_GENERIC_AUTOMOTIVE_COMPONENTS/README.md and the run report
     06_METADATA/Acquisition/acquisition_report.json.

It does NOT run validate_repo.py; the workflow runs it afterwards.

Usage:
    python3 acquire_assets.py [--sources id1,id2] [--plan acquisition_plan.json]
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "07_TOOLS_AND_CONVERSION" / "GLB_Optimization"))
from glb_parser import parse_glb_bytes, summarise  # noqa: E402
sys.path.insert(0, str(HERE))
from gltf_to_glb import pack_gltf  # noqa: E402

ASSET_ROOT = ROOT / "03_GENERIC_AUTOMOTIVE_COMPONENTS"
USER_AGENT = "Global-Automotive-3D-Assets acquisition/0.2 (+https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets)"

PERMITTED_LICENSES = {"CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "Public-Domain", "MIT", "Apache-2.0"}

CATEGORY_FOLDERS = {
    "engine": "Engine_Components",
    "transmission": "Transmission_Components",
    "suspension": "Suspension_Components",
    "braking": "Braking_Components",
    "steering": "Steering_Components",
    "electrical": "Electrical_Components",
    "cooling": "Cooling_System",
    "fuel": "Fuel_System",
    "exhaust": "Exhaust_System",
    "hvac": "HVAC_System",
    "interior": "Interior_Components",
    "exterior": "Exterior_Components",
    "wheels": "Wheels_And_Tires",
    "chassis": "Chassis_Components",
    "sensors": "Sensors_And_Electronics",
    "fasteners": "Fasteners_And_Small_Parts",
    "workshop": "Workshop_Equipment",
    "vehicles": "Complete_Vehicles",
}
CATEGORY_TITLES = {
    "engine": "Engine Components",
    "transmission": "Transmission Components",
    "suspension": "Suspension Components",
    "braking": "Braking Components",
    "steering": "Steering Components",
    "electrical": "Electrical Components",
    "cooling": "Cooling System",
    "fuel": "Fuel System",
    "exhaust": "Exhaust System",
    "hvac": "HVAC System",
    "interior": "Interior Components",
    "exterior": "Exterior Components",
    "wheels": "Wheels And Tires",
    "chassis": "Chassis Components",
    "sensors": "Sensors And Electronics",
    "fasteners": "Fasteners And Small Parts",
    "workshop": "Workshop Equipment",
    "vehicles": "Complete Vehicles",
}
VEHICLE_LEVEL_COMPONENTS = [
    "Exterior", "Interior", "Engine", "Transmission", "Chassis", "Suspension",
    "Braking_System", "Steering_System", "Electrical_System", "Fuel_System",
    "Cooling_System", "Exhaust_System", "HVAC_System", "Wheels_And_Tires",
    "Fasteners_And_Small_Parts",
]
LEVEL_LABELS = {
    "stock": "stock",
    "n1": "level 1 (street)",
    "n2": "level 2 (sport)",
    "n3": "level 3 (competition)",
    "n4": "level 4 (rally)",
    "n5": "level 5 (full build)",
    "special": "special prize part",
}
MESH_SUFFIXES = {".stl", ".obj", ".ply", ".off", ".dae"}


# --------------------------------------------------------------------------- utils
def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def today_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def id_part(text: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "-", str(text).upper()).strip("-")


def folder_part(text: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", " ", str(text)).strip()
    words = [w for w in cleaned.split() if w]
    out = "_".join(w[:1].upper() + w[1:] for w in words)
    return (out or "Asset")[:70]


def file_part(text: str, default: str = "asset") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", str(text).strip().lower()).strip("-.")
    return cleaned or default


def humanize_simready(ident: str) -> str:
    tokens = [t for t in ident.split("_") if t]
    variant = tokens[-1] if len(tokens) > 2 and re.fullmatch(r"[a-z]\d{2}", tokens[-1]) else None
    if variant:
        tokens = tokens[:-1]
    group = tokens[0] if tokens else ident
    words = tokens[1:] if len(tokens) > 1 else tokens
    title = " ".join(w[:1].upper() + w[1:] for w in words) or group
    return f"{title} (variant {variant})" if variant else title


# --------------------------------------------------------------------------- http
def fetch(url: str, max_bytes: int | None = None, timeout: int = 60, retries: int = 2,
          headers: dict | None = None) -> tuple[int, Any, bytes]:
    """GET url. Returns (status, headers, body). Never raises for HTTP errors."""
    parsed = urllib.parse.urlparse(url)
    request_headers = dict(headers or {})
    if parsed.hostname == "api.github.com" and os.environ.get("GITHUB_TOKEN"):
        request_headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    request_headers.setdefault("User-Agent", USER_AGENT)
    request_headers.setdefault("Accept", "*/*")
    last_error = None
    for attempt in range(retries + 1):
        request = urllib.request.Request(url, headers=request_headers)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                data = response.read(max_bytes) if max_bytes else response.read()
                return response.status, response.headers, data
        except urllib.error.HTTPError as exc:
            return exc.code, exc.headers, b""
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            time.sleep(1.5 * (attempt + 1))
    return 0, {}, b""


def fetch_json(url: str) -> Any:
    status, _, body = fetch(url)
    if status != 200:
        raise RuntimeError(f"HTTP {status} from {url}")
    return json.loads(body.decode("utf-8"))


def next_link(link_header: str | None, base: str) -> str | None:
    for part in (link_header or "").split(","):
        if 'rel="next"' in part:
            target = part.split(";")[0].strip().strip("<>")
            return urllib.parse.urljoin(base, target)
    return None


# --------------------------------------------------------------------------- conversion
def convert_mesh_bytes(data: bytes, suffix: str) -> tuple[bytes | None, str | None]:
    """Convert a mesh file to GLB with trimesh. Returns (glb_bytes, error)."""
    try:
        import trimesh  # noqa: PLC0415 - optional dependency
    except ImportError:
        return None, "trimesh_not_installed"
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / f"input{suffix}"
        source.write_bytes(data)
        try:
            loaded = trimesh.load(source, force="scene")
            scene = loaded if isinstance(loaded, trimesh.Scene) else trimesh.Scene(loaded)
            if not getattr(scene, "geometry", None):
                return None, "no_geometry_in_file"
            glb = scene.export(file_type="glb")
            if not isinstance(glb, (bytes, bytearray)) or not glb:
                return None, "exporter_returned_no_bytes"
            return bytes(glb), None
        except Exception as exc:  # noqa: BLE001
            return None, f"conversion_failed: {exc}"


# --------------------------------------------------------------------------- candidate builders
def base_candidate(source: dict, **fields: Any) -> dict:
    candidate = {
        "source_id": source["id"],
        "asset_type": source.get("asset_type"),
        "asset_id": "",
        "name": "",
        "category_key": "",
        "original_filename": "",
        "download_url": "",
        "source_url": source.get("page_url") or "",
        "preview_url": None,
        "documented_dimensions_m": None,
        "variant": None,
        "extra": {},
    }
    candidate.update(fields)
    return candidate


def candidates_github_tree(source: dict, stats: dict, existing_urls: set[str]) -> list[dict]:
    tree_url = (
        f"https://api.github.com/repos/{source['repo']}/git/trees/"
        f"{source.get('branch', 'main')}?recursive=1"
    )
    document = fetch_json(tree_url)
    if document.get("truncated"):
        print(f"  warn: {source['id']}: GitHub tree listing was truncated")
    prefix = source.get("models_prefix", "models/").lower()
    raw_base = f"https://raw.githubusercontent.com/{source['repo']}/{source.get('branch', 'main')}"
    out: list[dict] = []
    for entry in document.get("tree", []):
        path = entry.get("path", "")
        if entry.get("type") != "blob" or not path.lower().endswith(".glb"):
            continue
        if not path.lower().startswith(prefix):
            continue
        relative = path[len(prefix):]
        segments = relative.split("/")
        part = segments[0] if len(segments) > 1 else Path(relative).stem.split("_")[0]
        stem = Path(segments[-1]).stem
        level = stem.lower()[len(part) + 1:] if stem.lower().startswith(part.lower() + "_") else stem
        level = level or "stock"
        mapping = (source.get("part_map") or {}).get(part)
        if not mapping:
            fallback = source.get("fallback_category")
            if fallback:
                mapping = {"category": fallback, "display": part.replace("_", " ").capitalize()}
            else:
                stats["skipped_unmapped"] += 1
                continue
        label = LEVEL_LABELS.get(level, level.replace("_", " "))
        name = f"{mapping['display']} - {label}" if level in LEVEL_LABELS else f"{mapping['display']} - {label}"
        source_url = f"https://github.com/{source['repo']}/blob/{source.get('branch', 'main')}/{path}"
        if source_url in existing_urls:
            stats["skipped_existing"] += 1
            continue
        preview_rel = f"{source.get('previews_prefix', 'previews/')}{relative.rsplit('.', 1)[0]}{source.get('preview_ext', '.png')}"
        out.append(base_candidate(
            source,
            asset_id=f"{source['asset_id_prefix']}-{id_part(part)}-{id_part(level)}",
            name=name,
            category_key=mapping["category"],
            original_filename=Path(path).name,
            download_url=f"{raw_base}/{urllib.parse.quote(path)}",
            source_url=source_url,
            preview_url=f"{raw_base}/{urllib.parse.quote(preview_rel)}",
            variant=level,
            extra={"source_repository": f"https://github.com/{source['repo']}", "path_in_source": path},
        ))
    return out


def candidates_mint(source: dict, stats: dict, existing_urls: set[str], limits: dict) -> list[dict]:
    status, _, body = fetch(source["csv_url"])
    if status != 200:
        raise RuntimeError(f"Mint CSV HTTP {status}")
    rows: dict[str, dict] = {}
    for row in csv.DictReader(io.StringIO(body.decode("utf-8-sig"))):
        page = (row.get("source_page") or "").rstrip("/")
        slug = page.rsplit("/", 1)[-1]
        if slug:
            rows[slug] = row
    out: list[dict] = []
    slug_map = source.get("slugs") or {}
    if slug_map == "all":
        items = [(slug, source.get("category_key", "vehicles")) for slug in rows]
    else:
        items = list(slug_map.items())
    for slug, category_key in items:
        row = rows.get(slug)
        if not row:
            stats["skipped_missing_catalogue"] += 1
            continue
        source_url = (row.get("source_page") or f"https://mint.gg/free-3d-models/{slug}").strip()
        if source_url in existing_urls:
            stats["skipped_existing"] += 1
            continue
        glb_url = (row.get("glb_url") or "").strip()
        if not glb_url:
            stats["skipped_missing_catalogue"] += 1
            continue
        try:
            reported_size = int(row.get("glb_bytes") or 0)
        except ValueError:
            reported_size = 0
        if reported_size and reported_size > limits["max_file_bytes"]:
            stats["skipped_size_cap"] += 1
            continue
        try:
            dimensions = {
                "x": float(row.get("width_x_m") or 0),
                "y": float(row.get("height_y_m") or 0),
                "z": float(row.get("depth_z_m") or 0),
            }
        except ValueError:
            dimensions = None
        out.append(base_candidate(
            source,
            asset_id=f"{source['asset_id_prefix']}-{id_part(slug)}",
            name=(row.get("vehicle") or slug).strip(),
            category_key=category_key,
            original_filename=f"{slug}.glb",
            download_url=glb_url,
            source_url=source_url,
            preview_url=f"https://mint.gg/free-3d-models/{slug}.webp",
            documented_dimensions_m=dimensions,
            extra={
                "catalogue": "https://github.com/mintdotgg/free-3d-models",
                "collection": source.get("collection_url"),
                "reported_triangles": int(row["triangles"]) if (row.get("triangles") or "").isdigit() else None,
            },
        ))
    return out


def candidates_hf_dataset(source: dict, stats: dict, existing_urls: set[str]) -> list[dict]:
    url = source["tree_api"]
    entries: list[dict] = []
    for _ in range(12):
        status, headers, body = fetch(url)
        if status != 200:
            raise RuntimeError(f"Hugging Face tree API HTTP {status} for {source['dataset']}")
        entries.extend(json.loads(body.decode("utf-8")))
        link_header = headers.get("Link") if headers else None
        next_url = next_link(link_header, url)
        if not next_url:
            break
        url = next_url
    prefix_map = source.get("prefix_map") or {}
    id_map = source.get("id_map") or {}
    exclude = [p.lower() for p in source.get("exclude_prefixes") or []]
    max_file = source.get("max_file_bytes", 12582912)
    selected: list[tuple[str, int, str]] = []
    for entry in entries:
        path = entry.get("path", "")
        if not path.lower().endswith(".glb"):
            continue
        ident = Path(path).stem
        low = ident.lower()
        if any(low.startswith(prefix) for prefix in exclude):
            stats["skipped_excluded_prefix"] += 1
            continue
        # An id_map names individual files (a curated parts list); a prefix_map
        # matches a whole directory prefix.  id_map is checked first so a curated
        # entry can steer one file to a category its prefix would not imply.
        category_key = id_map.get(ident)
        if category_key is None:
            category_key = next((v for k, v in prefix_map.items() if low.startswith(k.lower())), None)
        if not category_key:
            stats["skipped_unmapped"] += 1
            continue
        size = int(entry.get("size") or 0)
        if size <= 0 or size > max_file:
            stats["skipped_size_cap"] += 1
            continue
        selected.append((ident, size, category_key))
    selected.sort(key=lambda item: (item[1], item[0]))
    max_assets = int(source.get("max_assets", 100000))
    max_total = int(source.get("max_total_bytes", 10 ** 12))
    chosen: list[dict] = []
    total = 0
    for ident, size, category_key in selected:
        if len(chosen) >= max_assets or total + size > max_total:
            stats["skipped_budget"] += 1
            continue
        resolve_base = source["resolve_base"]
        page_template = source.get("page_url_template", "{base}#{id}")
        page_url = page_template.format(base=source["page_url"], id=ident) if "{" in page_template else f"{source.get('page_url')}#{ident}"
        if page_url in existing_urls:
            stats["skipped_existing"] += 1
            continue
        chosen.append(base_candidate(
            source,
            asset_id=f"{source['asset_id_prefix']}-{id_part(ident)}",
            name=humanize_simready(ident),
            category_key=category_key,
            original_filename=f"{ident}.glb",
            download_url=f"{resolve_base}/glb/{ident}.glb",
            source_url=page_url,
            preview_url=f"{source['thumbs_base']}/{ident}.webp",
            variant=ident.split("_")[-1],
            extra={
                "source_dataset": f"https://huggingface.co/datasets/{source['dataset']}",
                "original_dataset_url": source.get("original_url_template", "").format(id=ident),
                "alternate_catalogue": "https://lib.corevisos.com/en/c/model/vehicle/",
                "source_id_in_catalogue": ident,
            },
        ))
        total += size
    return chosen


def candidates_direct_list(source: dict, stats: dict, existing_urls: set[str]) -> list[dict]:
    out: list[dict] = []
    for item in source.get("items") or []:
        slug = item["slug"]
        download_url = f"{source['resolve_base']}/{slug}.glb"
        source_url = f"{source.get('page_url')}#{slug}"
        if source_url in existing_urls:
            stats["skipped_existing"] += 1
            continue
        dims = item.get("dimensions_m")
        out.append(base_candidate(
            source,
            asset_id=f"{source['asset_id_prefix']}-{id_part(slug)}",
            name=item["name"],
            category_key=item["category"],
            original_filename=f"{slug}.glb",
            download_url=download_url,
            source_url=source_url,
            preview_url=f"{source['resolve_base']}/{slug}.webp",
            documented_dimensions_m={"width_depth_height_m": dims} if dims else None,
            extra={
                "reported_triangles": item.get("triangles_reported"),
                "catalogue": source.get("page_url"),
            },
        ))
    return out


POLYHAVEN_CATALOGUE_API = "https://api.polyhaven.com/assets?t=models"
POLYHAVEN_FILES_API = "https://api.polyhaven.com/files/{id}"
POLYHAVEN_PAGE_URL = "https://polyhaven.com/a/{id}"
POLYHAVEN_THUMB_URL = "https://cdn.polyhaven.com/asset_img/thumbs/{id}.png?width=512&height=512"
POLYHAVEN_LICENSE_URL = "https://polyhaven.com/license"


def candidates_polyhaven(source: dict, stats: dict, existing_urls: set[str],
                         limits: dict | None = None) -> list[dict]:
    """Build candidates for the Poly Haven CC0 models named in the plan.

    The public API (api.polyhaven.com, used under its own API Terms) lists the
    asset, its authors, its real-size dimensions in millimetres and the glTF
    bundle: one .gltf plus its .bin and its texture files.  Only the models the
    plan names are candidates; every other model in the catalogue is counted as
    skipped_unmapped.  The .gltf bundle is packed into one GLB by
    download_polyhaven_bundle, so the stored asset is self-contained.
    """
    status, _, body = fetch(POLYHAVEN_CATALOGUE_API)
    if status != 200:
        raise RuntimeError(f"Poly Haven asset catalogue HTTP {status}")
    catalogue = json.loads(body.decode("utf-8"))
    if not isinstance(catalogue, dict):
        raise RuntimeError("Poly Haven asset catalogue is not an object")
    resolution = str(source.get("resolution") or "1k")
    items = [item for item in (source.get("items") or []) if isinstance(item, dict)]
    named = {str(item.get("id") or "") for item in items}
    stats["skipped_unmapped"] += sum(1 for key in catalogue if key not in named)
    max_bundle = int(source.get("max_file_bytes", (limits or {}).get("max_file_bytes", 12582912)))
    max_assets = int(source.get("max_assets", 100000))
    max_total = int(source.get("max_total_bytes", 10 ** 12))
    chosen: list[dict] = []
    total_bytes = 0
    for item in items:
        ident = str(item.get("id") or "")
        entry = catalogue.get(ident)
        if not isinstance(entry, dict):
            stats["skipped_missing_catalogue"] += 1
            continue
        source_url = POLYHAVEN_PAGE_URL.format(id=ident)
        if source_url in existing_urls:
            stats["skipped_existing"] += 1
            continue
        status, _, files_body = fetch(POLYHAVEN_FILES_API.format(id=ident))
        if status != 200:
            stats["skipped_missing_catalogue"] += 1
            continue
        files = json.loads(files_body.decode("utf-8"))
        gltf = ((files.get("gltf") or {}).get(resolution) or {}).get("gltf")
        if not isinstance(gltf, dict) or not gltf.get("url"):
            stats["skipped_missing_catalogue"] += 1
            continue
        include = {
            str(name): str(meta.get("url"))
            for name, meta in (gltf.get("include") or {}).items()
            if isinstance(meta, dict) and meta.get("url")
        }
        bundle_bytes = int(gltf.get("size") or 0) + sum(
            int(meta.get("size") or 0) for meta in (gltf.get("include") or {}).values()
            if isinstance(meta, dict)
        )
        if bundle_bytes > max_bundle:
            stats["skipped_size_cap"] += 1
            continue
        if len(chosen) >= max_assets or total_bytes + bundle_bytes > max_total:
            stats["skipped_budget"] += 1
            continue
        try:
            millimetres = [float(v) for v in (entry.get("dimensions") or [])]
        except (TypeError, ValueError):
            millimetres = []
        dimensions = (
            {"x": round(millimetres[0] / 1000, 4), "y": round(millimetres[1] / 1000, 4),
             "z": round(millimetres[2] / 1000, 4)}
            if len(millimetres) == 3 and all(v > 0 for v in millimetres) else None
        )
        authors = ", ".join(sorted(str(name) for name in (entry.get("authors") or {}))) or "Poly Haven"
        candidate = base_candidate(
            source,
            asset_id=f"{source['asset_id_prefix']}-{id_part(ident)}",
            name=str(entry.get("name") or ident.replace("_", " ")),
            category_key=str(item.get("category") or "workshop"),
            original_filename=f"{ident}_{resolution}.glb",
            download_url=str(gltf["url"]),
            source_url=source_url,
            preview_url=POLYHAVEN_THUMB_URL.format(id=ident),
            documented_dimensions_m=dimensions,
            variant=resolution,
            author=f"{authors} (Poly Haven)",
            extra={
                "polyhaven_asset_id": ident,
                "polyhaven_catalogue": POLYHAVEN_CATALOGUE_API,
                "polyhaven_category": entry.get("category"),
                "polyhaven_tags": list(entry.get("tags") or [])[:8],
                "polyhaven_polycount_reported": entry.get("polycount"),
                "source_file": f"{ident}_{resolution}.gltf",
                "source_bundle_files": sorted(include),
                "licence_evidence": POLYHAVEN_LICENSE_URL,
            },
        )
        candidate["gltf_bundle"] = {
            "url": str(gltf["url"]),
            "include": include,
            "total_bytes": bundle_bytes,
            "resolution": resolution,
        }
        chosen.append(candidate)
        total_bytes += bundle_bytes
    return chosen


CANDIDATE_BUILDERS = {
    "github_tree": lambda source, stats, existing_urls, limits: candidates_github_tree(source, stats, existing_urls),
    "mint_csv": candidates_mint,
    "hf_dataset": lambda source, stats, existing_urls, limits: candidates_hf_dataset(source, stats, existing_urls),
    "direct_list": lambda source, stats, existing_urls, limits: candidates_direct_list(source, stats, existing_urls),
    "polyhaven_model": lambda source, stats, existing_urls, limits: candidates_polyhaven(
        source, stats, existing_urls, limits),
}


# --------------------------------------------------------------------------- download
def download_polyhaven_bundle(candidate: dict, limits: dict) -> dict:
    """Fetch a .gltf bundle, pack it into one GLB and keep the thumbnail.

    Any file of the bundle that fails, and any packer error, rejects the
    candidate: no partial bundle is stored.
    """
    bundle = candidate["gltf_bundle"]
    record: dict[str, Any] = {
        "candidate": candidate, "outcome": "failed", "reason": None,
        "data": None, "report": None, "preview": None,
        "converted_from": None, "original": None, "bytes_downloaded": 0,
    }
    status, _, gltf_bytes = fetch(bundle["url"], max_bytes=limits["max_file_bytes"] + 1)
    if status != 200 or not gltf_bytes:
        record["reason"] = f"HTTP {status} for the .gltf"
        return record
    downloaded = len(gltf_bytes)
    cached: dict[str, tuple[bytes, str | None]] = {}

    def resolve(uri: str) -> tuple[bytes, str | None]:
        nonlocal downloaded
        key = urllib.parse.unquote(uri)
        if key in cached:
            return cached[key]
        url = bundle["include"].get(key) or bundle["include"].get(uri)
        if not url:
            raise ValueError(f"the .gltf references {key!r} but the files API listed no URL for it")
        s, headers, data = fetch(url, max_bytes=limits["max_file_bytes"] + 1)
        if s != 200 or not data:
            raise ValueError(f"HTTP {s} for {key!r}")
        downloaded += len(data)
        content_type = (headers.get("Content-Type") or "").split(";")[0].strip().lower() if headers else None
        cached[key] = (data, content_type or None)
        return cached[key]

    try:
        glb = pack_gltf(gltf_bytes, resolve, max_bytes=limits["max_file_bytes"])
    except (ValueError, KeyError) as exc:
        record["outcome"] = "rejected"
        record["reason"] = f"glTF to GLB packing failed: {exc}"
        return record
    record["bytes_downloaded"] = downloaded
    report = parse_glb_bytes(glb, candidate["download_url"] + " (packed GLB from the glTF bundle)")
    if not report.valid:
        record["outcome"] = "rejected"
        record["reason"] = "packed GLB invalid: " + "; ".join(report.errors[:3])
        return record
    record.update(
        outcome="converted", data=glb, report=report, converted_from=".gltf",
        converted_by="07_TOOLS_AND_CONVERSION/Acquisition/gltf_to_glb.py",
        source_format="gltf", original=None,
    )
    preview_url = candidate.get("preview_url")
    if preview_url:
        p_status, _p_headers, p_data = fetch(preview_url, max_bytes=limits["max_preview_bytes"] + 1)
        if p_status == 200 and p_data and len(p_data) <= limits["max_preview_bytes"] and not p_data.lstrip().startswith(b"<"):
            extension = Path(urllib.parse.urlparse(preview_url).path).suffix.lower()
            if extension not in {".webp", ".jpg", ".jpeg", ".png", ".gif"}:
                extension = ".jpg"
            record["preview"] = {"data": p_data, "ext": extension, "url": preview_url}
    return record


def download_candidate(candidate: dict, limits: dict) -> dict:
    if candidate.get("gltf_bundle"):
        return download_polyhaven_bundle(candidate, limits)
    record: dict[str, Any] = {
        "candidate": candidate, "outcome": "failed", "reason": None,
        "data": None, "report": None, "preview": None,
        "converted_from": None, "original": None, "bytes_downloaded": 0,
    }
    status, headers, data = fetch(candidate["download_url"], max_bytes=limits["max_file_bytes"] + 1)
    if status != 200:
        record["reason"] = f"HTTP {status}"
        return record
    if not data:
        record["reason"] = "empty response"
        return record
    record["bytes_downloaded"] = len(data)
    if len(data) > limits["max_file_bytes"]:
        record["outcome"] = "rejected"
        record["reason"] = "file larger than max_file_bytes"
        return record

    suffix = Path(urllib.parse.urlparse(candidate["download_url"]).path).suffix.lower()
    content_type = (headers.get("Content-Type") or "").split(";")[0].strip().lower() if headers else ""

    if data[:4] == b"glTF":
        report = parse_glb_bytes(data, candidate["download_url"])
        if not report.valid:
            record["outcome"] = "rejected"
            record["reason"] = "invalid GLB: " + "; ".join(report.errors[:3])
            return record
        record.update(outcome="downloaded", data=data, report=report)
    elif suffix in MESH_SUFFIXES or suffix == ".fbx":
        glb, error = convert_mesh_bytes(data, suffix)
        if glb is None:
            record["outcome"] = "rejected"
            record["reason"] = f"conversion failed ({error})"
            return record
        report = parse_glb_bytes(glb, candidate["download_url"] + " (converted to GLB)")
        if not report.valid:
            record["outcome"] = "rejected"
            record["reason"] = "converted GLB invalid: " + "; ".join(report.errors[:3])
            return record
        record.update(outcome="converted", data=glb, report=report, converted_from=suffix,
                      original={"data": data, "ext": suffix})
    else:
        record["outcome"] = "rejected"
        record["reason"] = f"not a GLB (content-type {content_type or 'unknown'}, suffix {suffix or 'none'})"
        return record

    preview_url = candidate.get("preview_url")
    if preview_url:
        p_status, p_headers, p_data = fetch(preview_url, max_bytes=limits["max_preview_bytes"] + 1)
        if p_status == 200 and p_data and len(p_data) <= limits["max_preview_bytes"] and not p_data.lstrip().startswith(b"<"):
            extension = Path(urllib.parse.urlparse(preview_url).path).suffix.lower()
            if extension not in {".webp", ".jpg", ".jpeg", ".png", ".gif"}:
                extension = ".jpg"
            record["preview"] = {"data": p_data, "ext": extension, "url": preview_url}
    return record


# --------------------------------------------------------------------------- repository state
def scan_existing() -> dict:
    state = {"ids": set(), "folders": set(), "shas": {}, "source_urls": set()}
    for meta_path in sorted(ROOT.rglob("metadata.json")):
        if "07_TOOLS_AND_CONVERSION" in meta_path.parts:
            continue
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(meta, dict) or "asset_id" not in meta:
            continue
        state["ids"].add(meta.get("asset_id"))
        if isinstance(meta.get("sha256"), str):
            state["shas"][meta["sha256"]] = meta.get("asset_id")
        if isinstance(meta.get("source_url"), str):
            state["source_urls"].add(meta["source_url"])
        local = meta.get("local_path")
        if isinstance(local, str):
            parts = Path(local).parts
            if len(parts) >= 4:
                state["folders"].add(f"{parts[1]}/{parts[2]}")
    return state


def units_note_for(source: dict, extensions_used: list[str]) -> str:
    note = source.get("units_note") or "Units are not declared in glTF; check the source notes."
    if "KHR_mesh_quantization" in extensions_used:
        note += (
            " Positions are KHR_mesh_quantization integer values: bbox_min/max_model_units are "
            "quantization-space, not metres; dequantize before measuring."
        )
    return note


def compatibility_note(extensions_used: list[str], extensions_required: list[str]) -> str:
    """Describe loader requirements truthfully from the GLB's extension lists."""
    parts = []
    if "EXT_meshopt_compression" in extensions_required or "EXT_meshopt_compression" in extensions_used:
        parts.append(
            "Needs an EXT_meshopt_compression decoder (MeshoptDecoder in Three.js GLTFLoader, "
            "meshoptimizer in Godot 4.3+, glTF-Transform); browsers/loaders without it cannot load the file."
        )
    if "KHR_mesh_quantization" in extensions_required or "KHR_mesh_quantization" in extensions_used:
        parts.append(
            "Needs KHR_mesh_quantization support; positions are stored as integers, so accessor bounds are "
            "quantization-space values, not metres."
        )
    if "EXT_texture_webp" in extensions_required or "EXT_texture_webp" in extensions_used:
        parts.append("Textures are WebP (EXT_texture_webp).")
    if "KHR_physics_rigid_bodies" in extensions_used and "KHR_physics_rigid_bodies" not in extensions_required:
        parts.append(
            "Carries KHR_physics_rigid_bodies collision data; loaders that ignore it still render the visual mesh."
        )
    if not parts:
        parts.append(
            "Core glTF 2.0 plus the listed material extensions; loads in Three.js, Babylon.js, model-viewer, "
            "Unity (glTFast), Unreal, Godot and Blender."
        )
    return " ".join(parts)


# --------------------------------------------------------------------------- metadata
def build_metadata(source: dict, candidate: dict, record: dict, asset_id: str, local_path: str,
                   preview_path: str | None, original_local_path: str | None, attribution_text: str) -> dict:
    report = record["report"]
    category_folder = CATEGORY_FOLDERS[candidate["category_key"]]
    units = {
        "units": "metres, Y-up (glTF 2.0 convention)",
        "bbox_min_model_units": report.bounds_min,
        "bbox_max_model_units": report.bounds_max,
        "documented_dimensions_m": candidate.get("documented_dimensions_m"),
        "note": units_note_for(source, report.extensions_used),
    }
    notes = list(source.get("extra_notes") or [])
    if candidate["category_key"] == "sensors":
        notes.append("Engine control unit is an electronic module: filed under Sensors And Electronics.")
    if candidate.get("extra", {}).get("reported_triangles") and report.triangles:
        reported = candidate["extra"]["reported_triangles"]
        if abs(reported - report.triangles) > max(5, reported * 0.02):
            notes.append(f"Source-reported triangle count ({reported}) differs from the GLB accessor count ({report.triangles}).")
    meta = {
        "schema_version": "1.0",
        "asset_id": asset_id,
        "asset_name": candidate["name"],
        "original_filename": candidate["original_filename"],
        "asset_type": candidate.get("asset_type") or "component",
        "brand": "Unbranded",
        "vehicle_model": None,
        "model_year": None,
        "vehicle_generation": None,
        "component_name": candidate["name"],
        "component_category": category_folder,
        "original_file_format": "GLB",
        "converted_file_format": "GLB" if record["outcome"] == "converted" else None,
        "original_format_in_source": (record.get("source_format") or record["converted_from"] or "GLB").lstrip(".").upper(),
        "conversion_history": (
            [{
                "step": "convert_to_glb",
                "tool": record.get("converted_by") or "trimesh",
                "from": (record["converted_from"] or "").lstrip(".").upper(),
                "to": "GLB",
                "original_file_preserved_at": original_local_path,
                "performed_utc": now_iso(),
            }] if record["outcome"] == "converted" else []
        ),
        "source_url": candidate["source_url"],
        "download_url": candidate["download_url"],
        "author": candidate.get("author") or source.get("author"),
        "license_type": source.get("license_type"),
        "license_url": source.get("license_url"),
        "commercial_use_permitted": True,
        "attribution_required": bool(source.get("attribution_required")),
        "attribution_text": attribution_text,
        "file_size_bytes": len(record["data"]),
        "source_file_size_bytes": record["bytes_downloaded"],
        "polygon_count": report.triangles or None,
        "polygon_count_note": "Triangle count computed from the GLB accessors (mode-aware: triangles/strip/fan).",
        "texture_info": {
            "embedded": True,
            "textures": report.textures,
            "images": report.images,
            "note": "Textures, when present, are embedded in the GLB (no external URIs).",
        },
        "units_and_dimensions": units,
        "accuracy_class": source.get("accuracy_class"),
        "accuracy_notes": source.get("accuracy_notes"),
        "compatibility": {
            "gltf_version": report.gltf_version or "2.0",
            "container": "GLB",
            "extensions_used": report.extensions_used,
            "extensions_required": report.extensions_required,
            "notes": compatibility_note(report.extensions_used, report.extensions_required),
        },
        "download_status": "downloaded",
        "validation_status": "invalid" if not report.valid else ("valid_with_warnings" if report.warnings else "valid"),
        "local_path": local_path,
        "original_local_path": original_local_path,
        "preview_path": preview_path,
        "preview_source_url": record["preview"]["url"] if record.get("preview") else None,
        "sha256": report.sha256,
        "duplicate_detection_hash": report.sha256,
        "duplicate_of": None,
        "glb_report": summarise(report),
        "date_added": today_iso(),
        "acquisition_source_id": source["id"],
        "acquisition": candidate.get("extra") or {},
        "variant_level": candidate.get("variant"),
        "notes": notes,
    }
    return meta


# --------------------------------------------------------------------------- writing
def write_license_sources(sources: list[dict], report_notes: list[str]) -> None:
    target = ROOT / "06_METADATA" / "Licensing" / "sources"
    for source in sources:
        url = source.get("license_source_url")
        name = source.get("license_file_name")
        if not url or not name:
            continue
        status, _, body = fetch(url, max_bytes=200_000)
        if status != 200 or not body:
            report_notes.append(f"licence file not fetched for {source['id']} (HTTP {status})")
            continue
        target.mkdir(parents=True, exist_ok=True)
        (target / name).write_bytes(body)


def backfill_existing_metadata() -> int:
    """Add the newer quality-control fields to assets stored before this pipeline existed."""
    updated = 0
    for meta_path in sorted(ROOT.rglob("metadata.json")):
        if "07_TOOLS_AND_CONVERSION" in meta_path.parts:
            continue
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(meta, dict) or "asset_id" not in meta:
            continue
        changed = False
        glb = meta.get("glb_report") or {}
        used = glb.get("extensions_used") or []
        required = glb.get("extensions_required") or []
        if glb:
            expected_compat = compatibility_note(used, required)
            compatibility = meta.setdefault("compatibility", {})
            if compatibility.get("notes") != expected_compat:
                compatibility["notes"] = expected_compat
                changed = True
            if "KHR_mesh_quantization" in used:
                units = meta.setdefault("units_and_dimensions", {})
                current = units.get("note") or ""
                if "quantization-space" not in current:
                    units["note"] = current + (
                        " Positions are KHR_mesh_quantization integer values: bbox_min/max_model_units are "
                        "quantization-space, not metres; dequantize before measuring."
                    )
                    changed = True
        if meta.get("asset_type") == "component":
            if "duplicate_detection_hash" not in meta and isinstance(meta.get("sha256"), str):
                meta["duplicate_detection_hash"] = meta["sha256"]
                changed = True
            if "asset_name" not in meta and meta.get("component_name"):
                meta["asset_name"] = meta["component_name"]
                changed = True
            if "original_filename" not in meta and isinstance(meta.get("local_path"), str):
                meta["original_filename"] = Path(meta["local_path"]).name
                changed = True
            if "conversion_history" not in meta:
                meta["conversion_history"] = []
                changed = True
        if changed:
            meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            updated += 1
    return updated


def write_taxonomy() -> dict:
    counts: dict[str, dict[str, Any]] = {folder: {"count": 0, "asset_ids": []} for folder in CATEGORY_FOLDERS.values()}
    for meta_path in sorted(ASSET_ROOT.rglob("metadata.json")):
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        category = meta.get("component_category")
        if category in counts:
            counts[category]["count"] += 1
            counts[category]["asset_ids"].append(meta.get("asset_id"))
    taxonomy = {
        "schema_version": "1.1",
        "generated_by": "07_TOOLS_AND_CONVERSION/Acquisition/acquire_assets.py",
        "vehicle_level_components": VEHICLE_LEVEL_COMPONENTS,
        "generic_categories": [
            {
                "key": key,
                "title": CATEGORY_TITLES[key],
                "folder": f"03_GENERIC_AUTOMOTIVE_COMPONENTS/{CATEGORY_FOLDERS[key]}",
                "asset_count": counts[CATEGORY_FOLDERS[key]]["count"],
                "asset_ids": sorted(x for x in counts[CATEGORY_FOLDERS[key]]["asset_ids"] if x),
            }
            for key in CATEGORY_FOLDERS
        ],
        "note": "Counts are regenerated from the asset metadata.json files. Generic component assets are unbranded placeholders or generic designs and are not tied to any manufacturer, engine code or vehicle; see each asset's accuracy_class and accuracy_notes.",
    }
    out = ROOT / "06_METADATA" / "Components" / "component_taxonomy.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(taxonomy, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# 03 — Generic automotive components",
        "",
        "Canonical location for **unbranded** automotive component models (one asset per folder, each with",
        "`metadata.json`, the `.glb` and `preview.*`). `05_GLB_ASSETS/Individual_Components/` only holds a",
        "pointer table — do not duplicate binaries there.",
        "",
        "> This README is regenerated by `07_TOOLS_AND_CONVERSION/Acquisition/acquire_assets.py`.",
        "",
        "| Category folder | Category | Assets |",
        "| --- | --- | ---: |",
    ]
    for key in CATEGORY_FOLDERS:
        folder = CATEGORY_FOLDERS[key]
        lines.append(f"| `{folder}` | {CATEGORY_TITLES[key]} | {counts[folder]['count']} |")
    lines += [
        "",
        "Each asset's `metadata.json` records the exact licence (CC0 1.0 or CC BY 4.0), creator,",
        "attribution text, source and download URL, file size, triangle count, bounding box,",
        "duplicate-detection hash (SHA-256) and validation status. CC BY assets also carry",
        "`LICENSE-ATTRIBUTION.txt` next to the model.",
        "",
        "Accuracy classes are in `08_DOCUMENTATION/ACCURACY_CLASSES.md`; most component assets here are",
        "class D (generic low-poly or AI-generated designs) or class B/C (NVIDIA SimReady and vinish.dev).",
        "",
    ]
    readme = ASSET_ROOT / "README.md"
    readme.parent.mkdir(parents=True, exist_ok=True)
    readme.write_text("\n".join(lines), encoding="utf-8")
    return counts


def update_report(run_entry: dict) -> None:
    out = ROOT / "06_METADATA" / "Acquisition" / "acquisition_report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    existing: dict[str, Any] = {"schema_version": "1.0", "runs": []}
    if out.is_file():
        try:
            loaded = json.loads(out.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and isinstance(loaded.get("runs"), list):
                existing = loaded
        except Exception:  # noqa: BLE001
            pass
    existing["runs"] = ([run_entry] + existing.get("runs", []))[:20]
    existing["schema_version"] = "1.0"
    out.write_text(json.dumps(existing, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- release storage
RELEASE_IDS: dict[str, int] = {}


def api_request(method: str, url: str, body: bytes | None = None, headers: dict | None = None) -> tuple[int, bytes]:
    token = os.environ.get("GITHUB_TOKEN")
    request_headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        request_headers["Authorization"] = f"Bearer {token}"
    request_headers.update(headers or {})
    request = urllib.request.Request(url, data=body, headers=request_headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read() if exc.fp else b""
    except Exception as exc:  # noqa: BLE001
        return 0, str(exc).encode()


def release_id_for(tag: str) -> tuple[int | None, str | None]:
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not repo:
        return None, "GITHUB_REPOSITORY is not set"
    if not os.environ.get("GITHUB_TOKEN"):
        return None, "GITHUB_TOKEN is not set"
    if tag in RELEASE_IDS:
        return RELEASE_IDS[tag], None
    status, body = api_request("GET", f"https://api.github.com/repos/{repo}/releases/tags/{urllib.parse.quote(tag)}")
    if status == 200:
        RELEASE_IDS[tag] = int(json.loads(body.decode()).get("id"))
        return RELEASE_IDS[tag], None
    if status != 404:
        return None, f"GET release HTTP {status}"
    payload = json.dumps({
        "tag_name": tag,
        "name": f"Asset binaries: {tag}",
        "body": "Bulk automotive GLB binaries. Licence, creator and attribution are recorded per asset in the repository metadata.json files and in ASSET_INDEX.json.",
        "draft": False,
        "prerelease": False,
    }).encode("utf-8")
    status, body = api_request("POST", f"https://api.github.com/repos/{repo}/releases", payload, {"Content-Type": "application/json"})
    if status not in (200, 201):
        return None, f"create release HTTP {status}: {body[:200]!r}"
    RELEASE_IDS[tag] = int(json.loads(body.decode()).get("id"))
    return RELEASE_IDS[tag], None


def upload_release_asset(tag: str, filename: str, data: bytes) -> tuple[str | None, str | None]:
    repo = os.environ.get("GITHUB_REPOSITORY")
    release_id, error = release_id_for(tag)
    if release_id is None:
        return None, error
    url = f"https://uploads.github.com/repos/{repo}/releases/{release_id}/assets?name={urllib.parse.quote(filename)}"
    status, body = api_request("POST", url, data, {"Content-Type": "application/octet-stream", "Content-Length": str(len(data))})
    if status not in (200, 201):
        return None, f"upload HTTP {status}: {body[:200]!r}"
    return json.loads(body.decode()).get("browser_download_url"), None


# --------------------------------------------------------------------------- main
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Acquire automotive component assets from approved sources.")
    parser.add_argument("--plan", default=str(HERE / "acquisition_plan.json"))
    parser.add_argument("--sources", default=os.environ.get("ACQUIRE_SOURCES", ""))
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args(argv)

    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    limits = {"max_file_bytes": 12582912, "max_preview_bytes": 3145728}
    limits.update(plan.get("limits") or {})
    selected_ids = {x.strip() for x in args.sources.split(",") if x.strip()}

    state = scan_existing()
    used_ids = set(state["ids"])
    used_folders = set(state["folders"])
    seen_shas: dict[str, str] = dict(state["shas"])
    existing_urls = set(state["source_urls"])

    stats: dict[str, dict[str, int]] = {}
    run_sources: list[dict] = []
    failures: list[dict] = []
    rejections: list[dict] = []
    duplicates: list[dict] = []
    fatal_errors: list[str] = []
    run_notes: list[str] = []
    downloaded_total = 0

    for source in plan.get("sources", []):
        source_id = source.get("id")
        if not source.get("enabled", True) or (selected_ids and source_id not in selected_ids):
            continue
        if source.get("license_type") not in PERMITTED_LICENSES:
            fatal_errors.append(f"{source_id}: licence {source.get('license_type')!r} is not permitted for storage; source skipped")
            continue
        builder = CANDIDATE_BUILDERS.get(source.get("kind"))
        if builder is None:
            fatal_errors.append(f"{source_id}: unknown source kind {source.get('kind')!r}; source skipped")
            continue

        counter = defaultdict(int)
        stats[source_id] = counter
        validated_ids: list[str] = []
        # A source's own max_file_bytes governs both candidate selection and the
        # download cap; the plan-level value is the default for a source that
        # does not state one.  Without this a source's declared cap was ignored:
        # the per-file check used the global limit, so the SimReady assemblies
        # (up to 19 MB) were refused by the global 12 MB cap and a source that
        # declares a lower cap than the global had it silently raised.
        source_limits = dict(limits)
        if source.get("max_file_bytes"):
            source_limits["max_file_bytes"] = int(source["max_file_bytes"])
        try:
            candidates = builder(source, counter, existing_urls, source_limits)
        except Exception as exc:  # noqa: BLE001
            fatal_errors.append(f"{source_id}: candidate enumeration failed: {exc}")
            run_sources.append({"id": source_id, "kind": source.get("kind"), "fatal_error": str(exc)})
            continue
        counter["candidates"] = len(candidates)
        print(f"{source_id}: {len(candidates)} candidates (existing {counter['skipped_existing']}, unmapped {counter['skipped_unmapped']}, budget {counter['skipped_budget']})")

        records: list[dict] = []
        if candidates:
            with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
                futures = {pool.submit(download_candidate, candidate, source_limits): candidate for candidate in candidates}
                for future in as_completed(futures):
                    candidate = futures[future]
                    try:
                        records.append(future.result())
                    except Exception as exc:  # noqa: BLE001
                        records.append({"candidate": candidate, "outcome": "failed", "reason": f"exception: {exc}",
                                        "data": None, "report": None, "preview": None, "converted_from": None,
                                        "original": None, "bytes_downloaded": 0})
        order = {candidate["asset_id"]: index for index, candidate in enumerate(candidates)}
        records.sort(key=lambda rec: order.get(rec["candidate"]["asset_id"], 10 ** 9))

        for record in records:
            candidate = record["candidate"]
            if record["outcome"] == "failed":
                counter["failed"] += 1
                if len(failures) < 100:
                    failures.append({"source_id": source_id, "url": candidate["download_url"], "reason": record["reason"]})
                continue
            if record["outcome"] == "rejected":
                counter["rejected"] += 1
                if len(rejections) < 200:
                    rejections.append({"source_id": source_id, "asset_id": candidate["asset_id"],
                                       "url": candidate["download_url"], "reason": record["reason"]})
                continue

            report = record["report"]
            sha = report.sha256
            if sha in seen_shas:
                counter["duplicate"] += 1
                if len(duplicates) < 200:
                    duplicates.append({"source_id": source_id, "asset_id": candidate["asset_id"],
                                       "duplicate_of": seen_shas[sha], "sha256": sha})
                continue

            asset_id = candidate["asset_id"]
            suffix = 1
            while asset_id in used_ids:
                suffix += 1
                asset_id = f"{candidate['asset_id']}-{suffix:02d}"
            folder_base = f"{folder_part(candidate['name'])}_{source.get('folder_suffix', 'Asset')}"
            folder = folder_base
            category_folder = CATEGORY_FOLDERS[candidate["category_key"]]
            rel_root = source.get("root") or "03_GENERIC_AUTOMOTIVE_COMPONENTS"
            bump = 1
            while f"{category_folder}/{folder}" in used_folders:
                bump += 1
                folder = f"{folder_base}_{bump}"
            asset_dir = ROOT / rel_root / category_folder / folder
            asset_dir.mkdir(parents=True, exist_ok=True)

            filename = file_part(candidate["original_filename"], default=f"asset-{suffix}")
            if not filename.endswith(".glb"):
                filename += ".glb"
            storage = source.get("storage", "repository")
            local_path = None
            asset_url = None
            if storage == "github_release":
                asset_url, upload_error = upload_release_asset(
                    source.get("release_tag", "assets-bulk"), filename, record["data"]
                )
                if asset_url is None:
                    counter["failed"] += 1
                    if len(failures) < 100:
                        failures.append({"source_id": source_id, "url": candidate["download_url"],
                                         "reason": f"release upload failed: {upload_error}"})
                    continue
                counter["release_uploaded"] += 1
            else:
                (asset_dir / filename).write_bytes(record["data"])
                local_path = f"{rel_root}/{category_folder}/{folder}/{filename}"

            original_local_path = None
            if record["outcome"] == "converted" and record.get("original"):
                original_name = file_part(Path(candidate["original_filename"]).stem + record["original"]["ext"])
                (asset_dir / original_name).write_bytes(record["original"]["data"])
                original_local_path = f"{rel_root}/{category_folder}/{folder}/{original_name}"

            preview_path = None
            if record.get("preview"):
                preview_name = f"preview{record['preview']['ext']}"
                (asset_dir / preview_name).write_bytes(record["preview"]["data"])
                preview_path = f"{rel_root}/{category_folder}/{folder}/{preview_name}"
                counter["previews_saved"] += 1

            attribution_text = (source.get("attribution_text") or "").format(
                name=candidate["name"], download_url=candidate["download_url"], source_url=candidate["source_url"])
            if source.get("attribution_required"):
                (asset_dir / "LICENSE-ATTRIBUTION.txt").write_text(
                    f"{attribution_text}\n\nLicence: {source.get('license_type')} {source.get('license_url')}\n"
                    f"Asset: {candidate['name']}\nSource: {candidate['source_url']}\n"
                    f"Download: {candidate['download_url']}\nCreator: {source.get('author')}\n",
                    encoding="utf-8",
                )

            meta = build_metadata(source, candidate, record, asset_id, local_path, preview_path,
                                   original_local_path, attribution_text)
            meta["storage"] = storage
            if storage == "github_release":
                meta["asset_url"] = asset_url
                meta["release_tag"] = source.get("release_tag")
                meta["download_status"] = "external_storage"
                meta.setdefault("notes", []).append(
                    f"GLB binary stored as a GitHub Release asset ({source.get('release_tag')}); "
                    "download it from asset_url. metadata.json and preview stay in the git tree."
                )
            (asset_dir / "metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

            used_ids.add(asset_id)
            used_folders.add(f"{category_folder}/{folder}")
            seen_shas[sha] = asset_id
            validated_ids.append(asset_id)
            downloaded_total += 1
            counter["downloaded"] += 1
            if record["outcome"] == "converted":
                counter["converted"] += 1
            counter["validated"] += 1
            counter["bytes_downloaded"] += int(record["bytes_downloaded"])
            counter["bytes_stored"] += len(record["data"])
            if len(report.warnings):
                counter["validated_with_warnings"] += 1

        source_summary = {"id": source_id, "kind": source.get("kind"), "description": source.get("description")}
        source_summary.update({key: int(value) for key, value in sorted(counter.items())})
        # The ids of the assets this run actually stored for this source, so a
        # report can state exactly which assets the run added instead of
        # inferring it from an acquisition date that several runs may share.
        source_summary["validated_asset_ids"] = sorted(validated_ids)
        run_sources.append(source_summary)
        print(f"{source_id}: downloaded {counter['downloaded']} (converted {counter['converted']}), duplicates {counter['duplicate']}, rejected {counter['rejected']}, failed {counter['failed']}, bytes {counter['bytes_stored']}")

    write_license_sources(plan.get("sources", []), run_notes)
    backfilled = backfill_existing_metadata()
    if backfilled:
        run_notes.append(f"backfilled {backfilled} existing asset metadata.json files with the newer quality-control fields")
    counts = write_taxonomy()

    totals = defaultdict(int)
    for summary in run_sources:
        for key, value in summary.items():
            if isinstance(value, int):
                totals[key] += value
    run_entry = {
        "run_id": now_iso(),
        "trigger": "list of sources: " + ", ".join(sorted(selected_ids)) if selected_ids else "all enabled sources",
        "plan": "07_TOOLS_AND_CONVERSION/Acquisition/acquisition_plan.json",
        "totals": {
            "assets_discovered": totals["candidates"],
            "assets_downloaded": totals["downloaded"],
            "assets_converted": totals["converted"],
            "assets_validated": totals["validated"],
            "assets_validated_with_warnings": totals["validated_with_warnings"],
            "assets_duplicate_skipped": totals["duplicate"],
            "assets_rejected": totals["rejected"],
            "assets_failed_download": totals["failed"],
            "assets_already_present": totals["skipped_existing"],
            "assets_skipped_size_cap": totals["skipped_size_cap"],
            "assets_skipped_budget": totals["skipped_budget"],
            "assets_skipped_unmapped_part": totals["skipped_unmapped"],
            "bytes_stored": totals["bytes_stored"],
            "previews_saved": totals["previews_saved"],
        },
        "sources": run_sources,
        "component_category_counts": {folder: counts[folder]["count"] for folder in sorted(counts)},
        "failures": failures,
        "rejections": rejections,
        "duplicates": duplicates,
        "fatal_errors": fatal_errors,
        "notes": run_notes,
    }
    update_report(run_entry)

    print(f"TOTAL: downloaded {totals['downloaded']} | converted {totals['converted']} | validated {totals['validated']} | "
          f"duplicates {totals['duplicate']} | rejected {totals['rejected']} | failed {totals['failed']} | "
          f"already present {totals['skipped_existing']} | budget skips {totals['skipped_budget']}")
    for error in fatal_errors:
        print(f"  FATAL: {error}", file=sys.stderr)
    if fatal_errors:
        return 1
    if downloaded_total == 0 and (failures or rejections):
        print("no asset could be acquired and some candidates failed", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
