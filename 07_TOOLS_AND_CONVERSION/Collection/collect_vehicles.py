#!/usr/bin/env python3
"""Autonomous complete-vehicle acquisition engine (Phase 5.3 + Phase 5.4).

Collects two things, and only these: complete-vehicle photographs and complete-vehicle
GLB models. Everything is written into the collection tree

    assets/vehicles/<Region>/<Brand>/<Model>/<Generation>/images/*.jpg
    assets/vehicles/<Region>/<Brand>/<Model>/<Generation>/3d/<vehicle>.glb
    assets/vehicles/<Region>/<Brand>/<Model>/<Generation>/metadata.json

and summarised in data/collection/ledger.json (what was acquired, from where, with
which licence), data/collection/discovery.json (the discovery cache) and
data/collection/index.json (the canonical index the viewer reads).

Modes:
    --mode images        acquire Wikimedia Commons photographs for the catalog vehicles
    --mode glbs          copy the repository's own complete-vehicle GLBs into the collection
    --mode release-glbs  fetch complete-vehicle GLBs from the GitHub Release assets
    --mode discover      search the public discovery sources for complete-vehicle GLBs:
                         GitHub repository search (CC0 / CC-BY / CC-BY-SA repositories),
                         Hugging Face datasets (declared licence tag required) and the
                         Sketchfab public API (downloadable models are recorded; they
                         are only downloaded when a Sketchfab token is configured)
    --mode index         rebuild the index and the reports
    --mode all           images, glbs, release-glbs, discover, index (default)

Rules:
  * an image is downloaded only when its Commons licence is in the catalog's allowed set;
    the file page URL, licence, licence URL and author are recorded with it; logo, icon
    and drawing files are rejected, and a missing view is retried with a second query;
  * a GLB is only stored after its bytes match the recorded SHA-256 and the file parses
    as a valid GLB; a GLB that is not a complete vehicle (no mesh, under 1000 triangles)
    is rejected and recorded as rejected_incomplete_model;
  * a .gltf candidate is converted to GLB (buffers and images packed into the BIN chunk)
    when the source licence permits it; the conversion is recorded;
  * a SHA-256 already in the collection is never stored twice (checksum deduplication);
  * a vehicle already holding an image or a GLB is never downloaded again, so a run is
    incremental and resumable; every run is bounded by a file limit and a byte budget;
  * discovered repositories and datasets are cached in data/collection/discovery.json so
    a source is not searched again for 7 days while its pushed_at / sha is unchanged;
  * no source that requires a login or a payment is used: GitHub is read with the
    workflow token (or unauthenticated), Hugging Face with its public API, Sketchfab
    with its public API (downloads are recorded, not fetched, without a token);
  * a discovered GLB is matched to a catalog vehicle only on its own file stem and
    the source's own name / description (brand, model phrase as consecutive tokens,
    specific generation code, or a single catalog generation when the brand and
    model phrase identify exactly one catalog vehicle); a file named after
    something else inside a matching project stays a generic vehicle (Phase 5.8);
  * nothing is fabricated: an unknown field stays null.
"""
from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
import os
import re
import struct
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ASSETS = ROOT / "assets" / "vehicles"
DATA = ROOT / "data" / "collection"
REPORTS = ROOT / "reports" / "phase5_3"
ENGINE_REPORTS = ROOT / "reports" / "phase5_4"
P55_REPORTS = ROOT / "reports" / "phase5_5"
P57_REPORTS = ROOT / "reports" / "phase5_7"
LEDGER_PATH = DATA / "ledger.json"
INDEX_PATH = DATA / "index.json"
DISCOVERY_PATH = DATA / "discovery.json"
MAPPING_PATH = DATA / "mapping.json"
PARTIAL_ASSETS = ROOT / "assets" / "vehicles_partial"
CATALOG_PATH = HERE / "vehicle_catalog.json"
USER_AGENT = ("Global-Automotive-3D-Assets collector/1.0 "
              "(+https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets)")
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
GITHUB_API = "https://api.github.com"
GITHUB_OWN_REPO = "elikhademi68-sketch/Global-Automotive-3D-Assets"
HF_API = "https://huggingface.co/api"
SKETCHFAB_API = "https://api.sketchfab.com/v3"
for _path in (str(ROOT / "07_TOOLS_AND_CONVERSION" / "GLB_Optimization"),
              str(ROOT / "07_TOOLS_AND_CONVERSION" / "Acquisition")):
    if _path not in sys.path:
        sys.path.insert(0, _path)
from glb_parser import parse_glb_bytes  # noqa: E402

DEFAULT_IMAGE_LIMIT = 120
DEFAULT_IMAGE_BYTES = 40 * 1024 * 1024
DEFAULT_IMAGES_PER_VEHICLE = 3
DEFAULT_REPO_FILES = 40
DEFAULT_REPO_BYTES = 30 * 1024 * 1024
DEFAULT_REPO_MAX_FILE = 3 * 1024 * 1024
DEFAULT_RELEASE_LIMIT = 12
DEFAULT_RELEASE_BYTES = 24 * 1024 * 1024
DEFAULT_DISCOVER_FILES = 30
DEFAULT_DISCOVER_BYTES = 40 * 1024 * 1024
DISCOVER_MAX_FILE = 16 * 1024 * 1024
DISCOVER_WORKERS = 4
DISCOVERY_CACHE_DAYS = 7
IMAGE_MAX_BYTES = 2 * 1024 * 1024
THUMB_WIDTH = 1280
MIN_TRIANGLES = 1000
VIEWS = ["front", "rear", "side", "three_quarter", "interior", "unclassified"]

# Discovery sources. Every query is a plain public search; the licence of a candidate
# is read from the source itself and only mapped to the collection's licence set.
GITHUB_SEARCH_QUERIES = [
    "cars glb license:cc0-1.0",
    "vehicle glb license:cc0-1.0",
    "vehicles gltf license:cc0-1.0",
    "car models glb license:cc0-1.0",
    "automotive glb license:cc0-1.0",
    "car glb license:cc-by-4.0",
    "vehicle gltf license:cc-by-sa-4.0",
    "nvidia vehicle glb license:cc0-1.0",
]
# Queries aimed at production cars named by the catalog, and at NVIDIA's open sources.
# They are searched without assuming a licence: a repository licence or a per-file
# README licence statement is required before a candidate is stored, and a repository
# whose licence is not in the allowed set is recorded as rejected_licence otherwise.
CATALOG_GLB_QUERIES = [
    "real production car glb models",
    "car exploded view glb model",
    "production car 3d model glb",
    "car glb models collection",
    "bmw m3 glb",
    "tesla model 3 glb",
    "toyota corolla glb",
    "porsche 911 glb",
    "honda civic glb",
    "volkswagen golf glb",
    "ford mustang glb",
    "mercedes glb",
    "nissan gt-r glb",
    "ferrari glb",
    "peugeot 206 glb",
    "nvidia simready vehicle",
]
GITHUB_MAX_REPO_SCANS = 60
GITHUB_CATALOG_REPO_LIMIT = 4
GITHUB_RULES_VERSION = 4
# Per-catalog-vehicle search queries are generated from the catalog itself (Phase 5.8):
# every catalog vehicle without a complete GLB is searched by brand, model and generation
# code, and then by brand and model alone, on GitHub, Hugging Face and Sketchfab (public
# search; a Sketchfab download still needs the token).
CATALOG_SKETCHFAB_QUERY_LIMIT = 48
CATALOG_HF_TERM_LIMIT = 16
# Words that rule out a production-vehicle catalog match
NON_PRODUCTION_TOKENS = {
    "toy", "stylized", "stylised", "cartoon", "concept", "fantasy", "kart", "rally", "drift",
    "kit", "parts", "part", "formula", "racing", "race",
}
# Licence statements a README.md may carry for one model file (longest markers first)
README_LICENCE_MARKERS = [
    ("cc by-sa 4.0", "CC-BY-SA-4.0"), ("cc-by-sa-4.0", "CC-BY-SA-4.0"),
    ("cc by-sa 3.0", "CC BY-SA 3.0"), ("cc by-sa 2.0", "CC BY-SA 2.0"),
    ("cc by 4.0", "CC-BY-4.0"), ("cc-by-4.0", "CC-BY-4.0"),
    ("cc by 3.0", "CC BY 3.0"), ("cc by 2.0", "CC BY 2.0"),
    ("cc0 1.0", "CC0-1.0"), ("cc0-1.0", "CC0-1.0"), ("cc0", "CC0-1.0"),
    ("public domain", "Public domain"),
]
CONVERTIBLE_EXTENSIONS = (".glb", ".gltf", ".obj", ".stl")
GITHUB_LICENCE_MAP = {
    "cc0-1.0": "CC0-1.0",
    "cc-by-4.0": "CC-BY-4.0",
    "cc-by-3.0": "CC BY 3.0",
    "cc-by-2.0": "CC BY 2.0",
    "cc-by-sa-4.0": "CC-BY-SA-4.0",
    "cc-by-sa-3.0": "CC BY-SA 3.0",
    "cc-by-sa-2.0": "CC BY-SA 2.0",
    # Phase 5.8: permissive licences that permit commercial reuse with attribution.
    # Accepted only when the licence is the repository's own licence file as reported
    # by the GitHub API; the basis string records that (licence audit).
    "mit": "MIT",
    "apache-2.0": "Apache-2.0",
}
HF_SEARCH_TERMS = ["3d cars", "vehicle glb", "car gltf", "3d vehicles", "toyota corolla",
                   "honda civic", "porsche 911", "nvidia vehicle"]
HF_LICENCE_MAP = {
    "cc0-1.0": "CC0-1.0",
    "cc-by-4.0": "CC-BY-4.0",
    "cc-by-3.0": "CC BY 3.0",
    "cc-by-2.0": "CC BY 2.0",
    "cc-by-sa-4.0": "CC-BY-SA-4.0",
    "cc-by-sa-3.0": "CC BY-SA 3.0",
    "cc-by-sa-2.0": "CC BY-SA 2.0",
    "public-domain": "Public domain",
    "mit": "MIT",
    "apache-2.0": "Apache-2.0",
}
SKETCHFAB_QUERIES = ["car", "vehicle", "truck"]
SKETCHFAB_LICENCE_MAP = {
    "CC0 Public Domain Dedication": "CC0-1.0",
    "CC Attribution": "CC-BY-4.0",
    "CC Attribution-ShareAlike": "CC-BY-SA-4.0",
}
SKETCHFAB_MAX_FILE = 16 * 1024 * 1024
SKETCHFAB_DOWNLOAD_LIMIT = 3

# Name rules for discovered GLB candidates: a candidate is only stored when its path
# names a vehicle (or sits beside a car.json/vehicle.json), never a part.
VEHICLE_KEYWORDS = {
    "car", "cars", "vehicle", "vehicles", "truck", "trucks", "van", "vans", "bus", "buses",
    "autobus", "suv", "suvs", "pickup", "pickups", "sedan", "sedans", "hatchback",
    "hatchbacks", "coupe", "convertible", "convertibles", "roadster", "roadsters",
    "cabriolet", "fastback", "wagon", "estate", "jeep", "tractor", "tram", "taxi", "limo",
    "limousine", "ambulance", "carro", "carros", "caminhao", "caminhoes", "onibus",
    "ambulancia", "camion", "camioneta", "furgon", "furgoneta",
}
PART_TOKENS = {
    "part", "parts", "turbo", "turbocharger", "gearbox", "engine", "engines", "motor",
    "suspension", "brake", "brakes", "caliper", "calipers", "cage", "spoiler", "spoilers",
    "bumper", "bumpers", "door", "doors", "hood", "hoods", "bonnet", "seat", "seats",
    "steering", "wheel", "wheels", "rim", "rims", "tire", "tires", "tyre", "tyres",
    "mirror", "mirrors", "headlight", "headlights", "taillight", "taillights", "exhaust",
    "axle", "axles", "chassis", "dashboard", "interior", "grille", "battery", "radiator",
    "muffler", "mufflers", "shock", "shocks", "spring", "springs", "clutch",
    "transmission", "differential", "carburetor", "alternator", "starter", "piston",
    "pistons", "valve", "valves", "camshaft", "crankshaft", "fender", "fenders",
    "mudguard", "roofrack", "skirt", "skirts", "wing", "wings", "windshield", "wiper",
    "wipers", "horn", "bracket", "brackets", "mount", "mounts", "hub", "hubs", "spokes",
    "disc", "discs", "rotor", "rotors", "pads", "drum", "drums", "cooler", "panel",
    "panels", "trim",
}
SKIP_TOKENS = {
    "bicycle", "bicycles", "bicicleta", "bicicletas", "bike", "bikes", "moto", "motos",
    "motorcycle", "motorcycles", "motorbike", "motorbikes", "boat", "boats", "barco",
    "barcos", "ship", "ships", "plane", "planes", "aircraft", "ponto", "parada",
}
# Tokens of an interior-only model (no body / exterior part named beside them)
INTERIOR_TOKENS = {
    "interior", "dashboard", "dash", "seat", "seats", "steering", "cockpit", "console",
    "infotainment", "cabin", "upholstery", "headliner", "armrest", "glovebox",
    "speedometer", "gearstick", "shifter",
}
# Tokens in a source name that name something other than a vehicle: a GLB whose
# name carries one of them is not recorded as a complete vehicle, however well
# the repository name matches a catalog vehicle (alebarzal/mi-passat ships a
# Mudkip plushie in tools/passat-model/assets/mudkip.glb).
NON_VEHICLE_TOKENS = {
    "mudkip", "plush", "plushie", "peluche", "stuffed", "teddy", "doll", "figurine",
}
# Tokens that carry no identity on their own when a source name is matched to the catalog:
# a match needs the brand and the model (or the model and its generation) from the
# source's own name, never one generic word.
GENERIC_MODEL_TOKENS = {
    "car", "cars", "vehicle", "vehicles", "model", "models", "series", "class", "generation",
    "first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth",
    "edition", "new", "the", "unspecified", "glb", "gltf", "3d", "free", "low", "poly",
    "lowpoly", "complete", "body", "wheels", "wheel", "toy",
}
# Wikimedia Commons files that are not a photograph of a vehicle
IMAGE_REJECT_TOKENS = {
    "logo", "logos", "icon", "icons", "emblem", "emblems", "wordmark", "badge", "badges",
    "symbol", "symbols", "insignia", "crest", "monogram", "lettering", "drawing",
    "drawings", "sketch", "sketches", "render", "renders", "rendering", "illustration",
    "illustrations", "blueprint", "diagram", "diagrams", "poster", "posters", "brochure",
    "brochures", "signage",
}
DISCOVERED_MAKERS = {
    "zuujis_cc0": {"id": "zuujis_cc0", "name": "Zuujis CC0 game assets",
                   "country": "Unknown", "region": "World"},
    "vuena": {"id": "vuena", "name": "Vuena free game assets",
              "country": "Unknown", "region": "World"},
}
GLB_SOURCES = ("repository_complete_vehicles", "mint_free_3d_models", "github_discovered_vehicles",
               "huggingface_datasets", "sketchfab_discovered")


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


def fetch_json(url: str, timeout: int = 40, retries: int = 2,
               headers: dict[str, str] | None = None) -> Any:
    last_error = None
    attempts = max(1, retries) + 1
    for attempt in range(attempts):
        try:
            all_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
            if headers:
                all_headers.update(headers)
            request = urllib.request.Request(url, headers=all_headers)
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            last_error = f"{type(exc).__name__}: {exc}"
            if attempt + 1 < attempts:
                time.sleep(0.5 * (2 ** attempt))
    raise RuntimeError(last_error or "request failed")


def fetch_bytes(url: str, timeout: int = 60, retries: int = 2,
                headers: dict[str, str] | None = None) -> bytes:
    last_error = None
    attempts = max(1, retries) + 1
    for attempt in range(attempts):
        try:
            all_headers = {"User-Agent": USER_AGENT}
            if headers:
                all_headers.update(headers)
            request = urllib.request.Request(url, headers=all_headers)
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read()
        except Exception as exc:  # noqa: BLE001
            last_error = f"{type(exc).__name__}: {exc}"
            if attempt + 1 < attempts:
                time.sleep(0.5 * (2 ** attempt))
    raise RuntimeError(last_error or "request failed")


def strip_html(text: Any) -> str | None:
    if text is None:
        return None
    value = re.sub(r"<[^>]+>", " ", str(text))
    value = re.sub(r"\s+", " ", value).strip()
    return value or None


# --------------------------------------------------------------------------- discovery helpers
def github_headers() -> dict[str, str]:
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    token = os.environ.get("GITHUB_TOKEN") or ""
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def load_discovery() -> dict[str, Any]:
    doc = load_json(DISCOVERY_PATH)
    if not isinstance(doc, dict):
        doc = {}
    doc.setdefault("schema_version", "1.0")
    doc.setdefault("generated_by", "07_TOOLS_AND_CONVERSION/Collection/collect_vehicles.py")
    doc.setdefault("note", "Discovery cache of the vehicle collection: which repositories, datasets and "
                          "Sketchfab models were searched, when, under which licence and with what result, so a "
                          "source is not searched again while its pushed_at or sha is unchanged.")
    doc.setdefault("github_repositories", {})
    doc.setdefault("huggingface_datasets", {})
    doc.setdefault("sketchfab_models", {})
    return doc


def cached_recently(checked: Any, date: str, days: int = DISCOVERY_CACHE_DAYS) -> bool:
    try:
        when = datetime.strptime(str(checked)[:10], "%Y-%m-%d").date()
        now = datetime.strptime(str(date)[:10], "%Y-%m-%d").date()
    except ValueError:
        return False
    return timedelta(0) <= now - when < timedelta(days=days)


def path_tokens(path: str) -> set[str]:
    tokens: set[str] = set()
    for part in str(path or "").lower().replace("\\", "/").split("/"):
        stem = part.rsplit(".", 1)[0] if "." in part else part
        tokens.update(token for token in re.split(r"[^a-z0-9]+", stem) if token)
    return tokens


def classify_candidate(path: str, marker_dirs: set[str]) -> str:
    """Return 'vehicle', 'rejected_part', 'skipped_not_automotive' or 'rejected_irrelevant'."""
    tokens = path_tokens(path)
    if tokens & SKIP_TOKENS:
        return "skipped_not_automotive"
    if tokens & PART_TOKENS:
        return "rejected_part"
    directory = str(path).rsplit("/", 1)[0].lower() if "/" in path else ""
    if (tokens & VEHICLE_KEYWORDS) or directory in marker_dirs:
        return "vehicle"
    return "rejected_irrelevant"


def marker_directories(paths: Any) -> set[str]:
    """Directories holding a car.json / vehicle.json that marks its glb as a car."""
    markers: set[str] = set()
    for path in paths:
        parts = str(path).lower().split("/")
        if parts and parts[-1] in {"car.json", "vehicle.json"}:
            markers.add("/".join(parts[:-1]))
    return markers


def preview_for(glb_path: str, blobs: dict[str, Any], max_bytes: int) -> str | None:
    """A preview image of the model in the same source (same file stem only)."""
    low = glb_path.lower()
    stem = low.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    for path, node in blobs.items():
        low_path = str(path).lower()
        if not low_path.endswith((".png", ".jpg", ".jpeg", ".webp")):
            continue
        pstem = low_path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        if pstem not in {stem, f"{stem}-preview", f"{stem}_preview", f"{stem}-thumb"}:
            continue
        size = int(node.get("size") or 0)
        if size and size > max_bytes:
            continue
        return str(path)
    return None


def _pad4(data: bytes, filler: bytes = b"\x00") -> bytes:
    remainder = len(data) % 4
    return data if remainder == 0 else data + filler * (4 - remainder)


def gltf_to_glb(gltf_bytes: bytes, base_url: str, fetch: Callable[[str], bytes]) -> bytes:
    """Pack a .gltf (JSON) with its buffers and external images into one GLB 2.0 file.

    Buffer URIs (data: or relative files fetched with ``fetch``) are merged into a single
    BIN chunk and every bufferView reference (accessors, images, sparse accessors and
    extensions) is remapped to the merged bufferViews. Raises ValueError when the file
    cannot be converted.
    """
    try:
        doc = json.loads(gltf_bytes.decode("utf-8-sig"))
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"gltf is not valid JSON: {exc}") from exc
    if not isinstance(doc, dict):
        raise ValueError("gltf root is not an object")
    buffers = doc.get("buffers") or []
    old_views = [copy.deepcopy(view) for view in (doc.get("bufferViews") or []) if isinstance(view, dict)]
    if not old_views and not buffers and not any(isinstance(img, dict) and img.get("uri") and not str(img["uri"]).startswith("data:")
                                               for img in doc.get("images") or []):
        # nothing external to pack: a JSON-only GLB
        json_bytes = _pad4(json.dumps(doc, separators=(",", ":")).encode("utf-8"), b" ")
        return _wrap_glb(json_bytes, b"")

    bin_chunk = bytearray()
    merged_views: list[dict[str, Any]] = []

    def append_bytes(data: bytes) -> int:
        while len(bin_chunk) % 4:
            bin_chunk.append(0)
        offset = len(bin_chunk)
        bin_chunk.extend(data)
        return offset

    def load_uri(uri: str, declared: int | None) -> bytes:
        if uri.startswith("data:"):
            header, _, payload = uri.partition(",")
            if ";base64" not in header:
                raise ValueError("data URI is not base64 encoded")
            data = base64.b64decode(payload)
        else:
            data = fetch(urllib.parse.urljoin(base_url, uri))
        if declared is not None and len(data) != declared:
            raise ValueError(f"buffer length {len(data)} does not match byteLength {declared}")
        return data

    buffer_offsets: dict[int, int] = {}
    for index, buffer in enumerate(buffers):
        if not isinstance(buffer, dict):
            raise ValueError("buffer is not an object")
        uri = buffer.get("uri")
        if not isinstance(uri, str) or not uri:
            if any(view.get("buffer") == index for view in old_views):
                raise ValueError("a referenced buffer has no uri")
            continue
        declared = buffer.get("byteLength")
        declared = int(declared) if isinstance(declared, (int, float)) else None
        buffer_offsets[index] = append_bytes(load_uri(uri, declared))

    view_map: dict[int, int] = {}
    for old_index, view in enumerate(old_views):
        buffer_index = view.get("buffer")
        if not isinstance(buffer_index, int):
            continue
        base = buffer_offsets.get(buffer_index)
        if base is None:
            continue
        new_view = {key: value for key, value in view.items() if key not in ("byteOffset", "buffer")}
        new_view["buffer"] = 0
        new_view["byteOffset"] = base + int(view.get("byteOffset") or 0)
        new_view["byteLength"] = int(view.get("byteLength") or 0)
        view_map[old_index] = len(merged_views)
        merged_views.append(new_view)

    image_views: list[tuple[dict[str, Any], int]] = []
    for image in doc.get("images") or []:
        if not isinstance(image, dict):
            continue
        uri = image.get("uri")
        if not isinstance(uri, str) or not uri or uri.startswith("data:"):
            continue
        data = load_uri(uri, None)
        offset = append_bytes(data)
        merged_views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(data)})
        image.pop("uri", None)
        extension = str(uri).rsplit(".", 1)[-1].lower() if "." in str(uri) else "png"
        image["mimeType"] = "image/jpeg" if extension in ("jpg", "jpeg") else (
            "image/webp" if extension == "webp" else "image/png")
        image_views.append((image, len(merged_views) - 1))

    def remap(node: Any) -> Any:
        if isinstance(node, dict):
            for key, value in list(node.items()):
                if key == "bufferView" and isinstance(value, int) and not isinstance(value, bool):
                    if value not in view_map:
                        raise ValueError(f"bufferView {value} is not backed by a buffer")
                    node[key] = view_map[value]
                else:
                    remap(value)
        elif isinstance(node, list):
            for item in node:
                remap(item)
        return node

    remap(doc)
    for image, view_index in image_views:
        image["bufferView"] = view_index
    doc["bufferViews"] = merged_views
    doc["buffers"] = [{"byteLength": len(bin_chunk)}] if bin_chunk else []
    if not bin_chunk:
        doc.pop("buffers", None)
    doc.setdefault("asset", {})["version"] = "2.0"
    if not doc["asset"].get("generator"):
        doc["asset"]["generator"] = "Global-Automotive-3D-Assets collector gltf_to_glb"
    json_bytes = _pad4(json.dumps(doc, separators=(",", ":")).encode("utf-8"), b" ")
    return _wrap_glb(json_bytes, bytes(bin_chunk))


def _wrap_glb(json_chunk: bytes, bin_chunk: bytes) -> bytes:
    bin_padded = _pad4(bin_chunk) if bin_chunk else b""
    body = bytearray()
    body += len(json_chunk).to_bytes(4, "little") + (0x4E4F534A).to_bytes(4, "little") + json_chunk
    if bin_padded:
        body += len(bin_padded).to_bytes(4, "little") + (0x004E4942).to_bytes(4, "little") + bin_padded
    total = 12 + len(body)
    return b"glTF" + (2).to_bytes(4, "little") + total.to_bytes(4, "little") + bytes(body)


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
                                  "rejected_format": 0, "rejected_irrelevant": 0,
                                  "rejected_duplicate": 0, "failed": 0, "bytes": 0},
            "repository_complete_vehicles": {"considered": 0, "copied": 0, "skipped_existing": 0,
                                             "skipped_too_large": 0, "rejected_incomplete_model": 0, "bytes": 0},
            "mint_free_3d_models": {"considered": 0, "downloaded": 0, "failed": 0,
                                    "rejected_incomplete_model": 0, "bytes": 0},
            "github_discovered_vehicles": {"search_queries": 0, "repositories": 0, "considered": 0,
                                           "downloaded": 0, "partial_vehicles": 0, "converted_from_gltf": 0,
                                           "rejected_part": 0, "rejected_irrelevant": 0, "rejected_licence": 0,
                                           "rejected_incomplete_model": 0, "skipped_existing": 0,
                                           "skipped_duplicate": 0, "skipped_too_large": 0,
                                           "skipped_cached": 0, "failed": 0, "bytes": 0},
            "huggingface_datasets": {"search_queries": 0, "datasets": 0, "considered": 0,
                                     "downloaded": 0, "partial_vehicles": 0, "converted_from_gltf": 0,
                                     "rejected_part": 0, "rejected_irrelevant": 0, "rejected_licence": 0,
                                     "rejected_incomplete_model": 0, "skipped_existing": 0,
                                     "skipped_duplicate": 0, "skipped_too_large": 0, "skipped_cached": 0,
                                     "skipped_gated": 0, "failed": 0, "bytes": 0},
            "sketchfab_discovered": {"search_queries": 0, "models_recorded": 0,
                                     "compatible_licence_models": 0, "downloaded": 0,
                                     "converted_from_gltf": 0, "not_downloaded": 0,
                                     "rejected_incomplete_model": 0, "failed": 0, "bytes": 0},
        },
        "runs": [],
        "vehicles": {},
        "partial_models": [],
    }


def load_ledger() -> dict[str, Any]:
    ledger = load_json(LEDGER_PATH) or {}
    base = empty_ledger()
    merged = {**base, **ledger}
    existing_sources = ledger.get("sources") or {}
    merged["sources"] = {}
    for name, defaults in base["sources"].items():
        merged["sources"][name] = {**defaults, **(existing_sources.get(name) or {})}
    for name, values in existing_sources.items():
        merged["sources"].setdefault(name, values)
    merged["vehicles"] = ledger.get("vehicles") or {}
    merged["runs"] = ledger.get("runs") or []
    merged["partial_models"] = ledger.get("partial_models") or []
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


def source_makers(makers: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    merged = dict(makers)
    for key, maker in DISCOVERED_MAKERS.items():
        merged.setdefault(key, maker)
    return merged


def maker_for_source(owner: str, repo: str, makers: dict[str, dict[str, Any]]) -> str:
    low = f"{owner} {repo}".lower()
    if "mintdotgg" in low:
        return "mint_originals" if "mint_originals" in makers else "unbranded"
    for maker_id in ("kayquer", "khronos", "zuujis_cc0", "vuena"):
        if maker_id.split("_")[0] in low and maker_id in makers:
            return maker_id
    return "unbranded"


def discovered_category(text: str) -> str:
    tokens = path_tokens(text)
    if "hypercar" in tokens:
        return "hypercar"
    if "supercar" in tokens:
        return "supercar"
    if "crossover" in tokens:
        return "crossover"
    if tokens & {"suv", "suvs"}:
        return "suv"
    if tokens & {"pickup", "pickups", "truck", "trucks", "caminhao", "caminhoes", "camioneta"}:
        return "pickup"
    if tokens & {"van", "vans", "minivan", "ambulancia", "furgon", "furgoneta", "onibus", "bus",
                 "buses", "autobus"}:
        return "van"
    if tokens & {"sport", "sports", "sportscar", "coupe", "roadster", "convertible", "cabriolet",
                 "fastback"}:
        return "sports_car"
    return "passenger_car"


def discovered_fuel(text: str) -> str:
    tokens = path_tokens(text)
    if tokens & {"electric", "eletrico", "electrico", "ev", "bev"}:
        return "electric"
    if tokens & {"hybrid", "hibrido"}:
        return "hybrid"
    if "diesel" in tokens:
        return "diesel"
    if tokens & {"petrol", "gasoline"}:
        return "petrol"
    return "unknown"


def discovered_model_name(stem: str, car_name: Any = None) -> str:
    if isinstance(car_name, str) and car_name.strip():
        return car_name.strip()
    words = re.sub(r"[_\-]+", " ", str(stem or "")).strip()
    return words.title() if words else "unspecified"


def discovered_identity(catalog: dict[str, Any], source: str, makers: dict[str, dict[str, Any]], *,
                        maker_id: str, source_key: str, path: str, model_name: str,
                        source_url: str, source_page: str) -> dict[str, Any]:
    maker = makers.get(maker_id) or makers.get("unbranded") or {}
    stem = str(path).rsplit("/", 1)[-1].rsplit(".", 1)[0]
    text = f"{model_name} {path}"
    country = str(maker.get("country") or "Unknown")
    return {
        "vehicle_id": f"{slug(maker_id)}-{source}-{slug(source_key)}-{slug(stem)}",
        "manufacturer_id": maker_id,
        "brand": maker.get("name") or "Unbranded",
        "model": model_name,
        "generation": "unspecified",
        "model_years": None,
        "body_style": None,
        "category": discovered_category(text),
        "fuel": discovered_fuel(text),
        "country": country,
        "region": maker.get("region") or region_of(catalog, country),
        "origin": "discovered",
        "source_url": source_url,
        "source_page": source_page,
    }


# --------------------------------------------------------------------------- commons images
def classify_view(title: str) -> str:
    low = str(title or "").lower()
    if "interior" in low or "dashboard" in low or "cockpit" in low:
        return "interior"
    if any(marker in low for marker in ("three-quarter", "three quarter", "threequarter", "3/4", "3-4",
                                        "quarter view")):
        return "three_quarter"
    if "rear" in low or "back" in low or "tail" in low:
        return "rear"
    if "side" in low:
        return "side"
    if "front" in low:
        return "front"
    return "unclassified"


def title_is_logo_or_drawing(title: str) -> bool:
    """Commons files named as logos, icons, emblems, drawings or renders are not photographs."""
    name = str(title or "").rsplit("/", 1)[-1].lower()
    stem = name.rsplit(".", 1)[0] if "." in name else name
    tokens = {token for token in re.split(r"[^a-z0-9]+", stem) if token}
    return bool(tokens & IMAGE_REJECT_TOKENS)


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


def query_list_for_vehicle(vehicle: dict[str, Any]) -> list[str]:
    """The catalog query first, then a wider brand + model query when views are missing."""
    primary = str(vehicle.get("commons_query") or f"{vehicle.get('brand')} {vehicle.get('model')}").strip()
    fallback = f"{vehicle.get('brand')} {vehicle.get('model')}".strip()
    queries = [primary] if primary else []
    if fallback and fallback.lower() != primary.lower():
        queries.append(fallback)
    return queries


def acquire_images(catalog: dict[str, Any], ledger: dict[str, Any], *, limit: int, max_bytes: int,
                   per_vehicle: int, run_id: str, date: str) -> tuple[int, int]:
    makers, _ = catalog_maps(catalog)
    allowed = set(catalog.get("allowed_image_licences") or [])
    stats = ledger["sources"]["wikimedia_commons"]
    stats.setdefault("rejected_irrelevant", 0)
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
        for query in query_list_for_vehicle(vehicle):
            if acquired >= limit or bytes_used >= max_bytes or len(record["images"]) >= per_vehicle:
                break
            stats["searched"] += 1
            try:
                result = commons_images(query, limit=10)
            except Exception as exc:  # noqa: BLE001
                stats["failed"] += 1
                ledger.setdefault("errors", []).append({"vehicle": identity["vehicle_id"], "stage": "commons_query",
                                                        "query": query, "error": str(exc)})
                continue
            for page in result["pages"]:
                if acquired >= limit or bytes_used >= max_bytes or len(record["images"]) >= per_vehicle:
                    break
                info = (page.get("imageinfo") or [{}])[0]
                stats["candidates"] += 1
                title = str(page.get("title") or "")
                if title_is_logo_or_drawing(title):
                    stats["rejected_irrelevant"] += 1
                    continue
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
                time.sleep(0.2)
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


# --------------------------------------------------------------------------- discovered GLBs
def store_discovered_glb(ledger: dict[str, Any], *, identity: dict[str, Any], data: bytes, info: dict[str, Any],
                         licence: str, licence_basis: str, source: str, asset_id: str, source_url: str,
                         source_page: str, run_id: str, date: str, shas: set[str]) -> tuple[str, int]:
    """Validate nothing here: data is already a checked complete vehicle. Store and record it."""
    sha = sha256_of_bytes(data)
    if sha in shas:
        return "duplicate", 0
    record = vehicle_record(ledger, identity)
    if record.get("glb"):
        return "existing", 0
    directory = identity_dirs(identity) / "3d"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{identity['vehicle_id']}.glb"
    path.write_bytes(data)
    shas.add(sha)
    record["glb"] = {
        "file": rel(path),
        "sha256": sha,
        "bytes": len(data),
        "nodes": info["nodes"],
        "meshes": info["meshes"],
        "triangles": info["triangles"],
        "materials": info.get("materials"),
        "textures": info.get("textures"),
        "images": info.get("images"),
        "vertices": info.get("vertices"),
        "licence": licence,
        "licence_basis": licence_basis,
        "attribution_required": licence not in {"CC0-1.0", "CC0", "Public domain"},
        "source": source,
        "asset_id": asset_id,
        "source_url": source_url,
        "source_page": source_page,
        "match_kind": "generic_vehicle",
        "acquired_on": date,
        "run_id": run_id,
    }
    return "stored", len(data)


def store_preview_bytes(ledger: dict[str, Any], *, identity: dict[str, Any], data: bytes, name: str,
                         licence: str, licence_basis: str, source: str, asset_id: str, source_url: str,
                         source_page: str, run_id: str, date: str, shas: set[str]) -> int:
    """Store the source model's own preview image as a photograph of the vehicle."""
    if not data or len(data) > IMAGE_MAX_BYTES:
        return 0
    if not (data[:3] == b"\xff\xd8\xff" or data[:8] == b"\x89PNG\r\n\x1a\n" or data[:4] == b"RIFF"):
        return 0
    sha = sha256_of_bytes(data)
    if sha in shas:
        return 0
    record = vehicle_record(ledger, identity)
    directory = identity_dirs(identity) / "images"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_bytes(data)
    shas.add(sha)
    mime = ("image/png" if data[:8] == b"\x89PNG\r\n\x1a\n"
            else "image/webp" if data[:4] == b"RIFF" else "image/jpeg")
    record["images"].append({
        "file": rel(path),
        "view": "unclassified",
        "sha256": sha,
        "bytes": len(data),
        "mime": mime,
        "licence": licence,
        "licence_basis": licence_basis,
        "author": None,
        "description": "the source model's own preview image",
        "source": source,
        "source_page": source_page,
        "source_url": source_url,
        "asset_id": asset_id,
        "acquired_on": date,
        "run_id": run_id,
    })
    return len(data)


def hint_is_not_a_vehicle(name_hint: str) -> list[str]:
    """Tokens in a source name that say the GLB is not a vehicle model at all.

    The Mudkip plushie in alebarzal/mi-passat is the case this guard exists for:
    its repository is about a Volkswagen Passat B8, its licence statement is real
    and the file is a valid GLB, but the model itself is a stuffed toy that sits
    in the car's boot. A source-name token that names another object rejects the
    GLB for vehicle identity, so the collector cannot record it as a complete
    vehicle again. "toy" is not in the list: ToyCar.glb is a real Khronos vehicle
    sample.
    """
    return sorted(path_tokens(name_hint) & NON_VEHICLE_TOKENS)


def classify_glb_asset(data: bytes, name_hint: str = "") -> dict[str, Any]:
    """Classify one GLB: complete vehicle, partial vehicle, component, interior-only or unverified.

    The classification is evidence only: geometry (mesh / triangle counts, validity),
    the mesh names the file itself carries and the source name. It never claims a
    mechanical part or fitment.
    """
    try:
        report = parse_glb_bytes(data, label="candidate.glb")
    except Exception as exc:  # noqa: BLE001
        return {"classification": "unverified", "reason": f"GLB parse failed: {exc}", "evidence": {}}
    evidence = {"valid": bool(report.valid), "errors": list(report.errors), "nodes": report.nodes,
                "meshes": report.meshes, "triangles": report.triangles, "materials": report.materials,
                "textures": report.textures, "images": report.images, "mesh_names": list(report.parts)[:12]}
    if not report.valid:
        return {"classification": "unverified",
                "reason": "GLB is not valid: " + "; ".join(report.errors or ["unknown"]), "evidence": evidence}
    if report.meshes < 1:
        return {"classification": "unverified", "reason": "the GLB carries no mesh", "evidence": evidence}
    mesh_tokens: set[str] = set()
    for part in report.parts or []:
        mesh_tokens |= path_tokens(part)
    hint_tokens = path_tokens(name_hint)
    tokens = mesh_tokens or hint_tokens
    evidence["mesh_tokens"] = sorted(tokens)
    not_a_vehicle = hint_is_not_a_vehicle(name_hint)
    if not_a_vehicle:
        evidence["not_a_vehicle_tokens"] = not_a_vehicle
        return {"classification": "individual_component",
                "reason": "the source name says the model is not a vehicle: "
                          + ", ".join(not_a_vehicle),
                "evidence": evidence}
    interior_words = sorted(tokens & INTERIOR_TOKENS)
    other_parts = sorted((tokens & PART_TOKENS) - INTERIOR_TOKENS - {"steering"})
    hint_parts = sorted((hint_tokens & PART_TOKENS) - INTERIOR_TOKENS - {"steering"})
    hint_vehicles = sorted(hint_tokens & VEHICLE_KEYWORDS)
    if interior_words and not other_parts:
        return {"classification": "interior_only",
                "reason": "the meshes name interior parts only: " + ", ".join(interior_words),
                "evidence": evidence}
    if report.triangles >= MIN_TRIANGLES:
        if hint_parts and not hint_vehicles:
            return {"classification": "individual_component",
                    "reason": "a part-named model: " + ", ".join(hint_parts), "evidence": evidence}
        return {"classification": "complete_vehicle", "reason": None, "evidence": evidence}
    if hint_parts and not hint_vehicles:
        return {"classification": "individual_component",
                "reason": "a part-named model: " + ", ".join(hint_parts), "evidence": evidence}
    if (tokens | hint_tokens) & VEHICLE_KEYWORDS:
        return {"classification": "partial_vehicle",
                "reason": f"vehicle-like GLB with {report.meshes} mesh(es) and {report.triangles} triangles "
                          f"(under {MIN_TRIANGLES})",
                "evidence": evidence}
    if other_parts:
        return {"classification": "individual_component",
                "reason": "the meshes name vehicle parts only: " + ", ".join(other_parts),
                "evidence": evidence}
    return {"classification": "unverified",
            "reason": f"GLB with {report.triangles} triangles under {MIN_TRIANGLES} with no vehicle evidence",
            "evidence": evidence}


def _catalog_text_words(text: Any) -> str:
    return " ".join(t for t in re.split(r"[^a-z0-9]+", str(text or "").lower()) if t)


_MODEL_INDEX_CACHE: dict[tuple[int, int], dict[tuple[str, tuple[str, ...]], list[dict[str, Any]]]] = {}


def catalog_brand_tokens(vehicle: dict[str, Any]) -> list[str]:
    tokens = [t for t in path_tokens(f"{vehicle.get('brand') or ''} {vehicle.get('manufacturer_id') or ''}")
              if t and t not in GENERIC_MODEL_TOKENS
              and t not in {"motors", "motor", "company", "group", "automobiles", "auto", "khodro"}]
    if not tokens:
        tokens = [t for t in path_tokens(str(vehicle.get("manufacturer_id") or "")) if t]
    return tokens


def catalog_model_phrase(vehicle: dict[str, Any]) -> tuple[str, ...]:
    return tuple(t for t in re.split(r"[^a-z0-9]+", str(vehicle.get("model") or "").lower()) if t)


def catalog_identity_index(catalog: dict[str, Any]) -> dict[tuple[str, tuple[str, ...]], list[dict[str, Any]]]:
    """Map a brand token + model phrase to the catalog vehicles that carry both."""
    key = (id(catalog), len(catalog.get("vehicles") or []))
    cached = _MODEL_INDEX_CACHE.get(key)
    if cached is not None:
        return cached
    index: dict[tuple[str, tuple[str, ...]], list[dict[str, Any]]] = {}
    for vehicle in catalog.get("vehicles") or []:
        model = catalog_model_phrase(vehicle)
        for brand in catalog_brand_tokens(vehicle):
            index.setdefault((brand, model), []).append(vehicle)
    _MODEL_INDEX_CACHE.clear()
    _MODEL_INDEX_CACHE[key] = index
    return index


def catalog_search_queries(catalog: dict[str, Any], ledger: dict[str, Any] | None = None,
                           *, limit: int | None = None) -> tuple[list[str], list[str]]:
    """Phase 5.8 catalog-driven queries: (exact generation queries, broad model queries).

    Every catalog vehicle that does not yet hold a complete GLB gets a query with its
    brand, model and generation code, and a query with its brand and model alone.
    """
    with_glb: set[str] = set()
    if isinstance(ledger, dict):
        for vehicle_id, record in (ledger.get("vehicles") or {}).items():
            if isinstance(record, dict) and record.get("glb"):
                with_glb.add(str(vehicle_id))
    exact: list[str] = []
    broad: list[str] = []
    for vehicle in catalog.get("vehicles") or []:
        if str(vehicle.get("vehicle_id")) in with_glb:
            continue
        brand = _catalog_text_words(vehicle.get("brand") or vehicle.get("manufacturer_id"))
        model_words = [t for t in re.split(r"[^a-z0-9]+", str(vehicle.get("model") or "").lower()) if t]
        model = " ".join(model_words)
        gen_words = [t for t in re.split(r"[^a-z0-9]+", str(vehicle.get("generation") or "").lower())
                     if t and t not in GENERIC_MODEL_TOKENS]
        gen = " ".join(gen_words)
        if not brand or not model:
            continue
        if gen:
            exact.append(f"{brand} {model} {gen} glb")
        broad.append(f"{brand} {model} glb")
    exact = list(dict.fromkeys(exact))
    broad = [q for q in dict.fromkeys(broad) if q not in set(exact)]
    if limit is not None:
        exact = exact[:limit]
        broad = broad[:limit]
    return exact, broad


def catalog_search_terms(catalog: dict[str, Any], ledger: dict[str, Any] | None = None,
                         *, limit: int | None = None) -> list[str]:
    """Brand + model (+ generation) search terms derived from the catalog (HF / Sketchfab)."""
    exact, broad = catalog_search_queries(catalog, ledger, limit=limit)
    terms: list[str] = []
    for query in exact + broad:
        term = query[:-4].strip() if query.endswith(" glb") else query
        if term not in terms:
            terms.append(term)
    return terms


def candidate_path_supports_match(vehicle: dict[str, Any], path: str) -> bool:
    """The candidate's own file stem must carry a brand or model token of the matched vehicle.

    A repository description or a directory name is not enough: a file called ``mudkip.glb``
    inside a Passat project is not the Passat, so only the file stem is checked here.
    """
    filename = str(path or "").rsplit("/", 1)[-1]
    stem = filename.rsplit(".", 1)[0] if "." in filename else filename
    tokens = {t for t in re.split(r"[^a-z0-9]+", stem.lower()) if t}
    brand = {t for t in catalog_brand_tokens(vehicle) if t}
    model = {t for t in catalog_model_phrase(vehicle) if t not in GENERIC_MODEL_TOKENS}
    return bool(tokens & (brand | model))


def catalog_match(catalog: dict[str, Any], *, name_text: str,
                  path_text: str = "") -> tuple[dict[str, Any] | None, list[str]]:
    """Match a source's own name/path to a catalog vehicle, never on one weak word.

    A match requires a distinctive brand token and every model token to appear in the
    source's own name or path, and the model must be strong enough: two or more model
    tokens, one token of four or more characters, a multi-digit number, or the model
    together with its generation tokens. Generic words (car, vehicle, model, series,
    class, first/second/...) are ignored.
    """
    tokens_list = [t for t in re.split(r"[^a-z0-9]+", f"{name_text} {path_text}".lower()) if t]
    tokens = set(tokens_list)
    if not tokens or tokens & NON_PRODUCTION_TOKENS:
        return None, []
    year = year_from_name(f"{name_text} {path_text}")

    def consecutive(phrase: list[str], source: list[str]) -> bool:
        if not phrase or len(phrase) > len(source):
            return False
        for start in range(len(source) - len(phrase) + 1):
            if source[start:start + len(phrase)] == phrase:
                return True
        return False

    for vehicle in catalog.get("vehicles") or []:
        brand_tokens = catalog_brand_tokens(vehicle)
        brand_hits = [t for t in brand_tokens if t in tokens]
        if not brand_hits:
            continue
        model_phrase = list(catalog_model_phrase(vehicle))
        model_distinct = [t for t in model_phrase if t not in GENERIC_MODEL_TOKENS and t not in {"khodro"}]
        if not model_distinct:
            continue
        phrase_ok = consecutive(model_phrase, tokens_list)
        tokens_ok = all(t in tokens for t in model_distinct)
        strong_model = bool(phrase_ok) or (tokens_ok and (
            len(model_distinct) >= 2 or any(len(t) >= 4 for t in model_distinct)
            or any(t.isdigit() and len(t) >= 2 for t in model_distinct)))
        generation_tokens = [t for t in path_tokens(str(vehicle.get("generation") or ""))
                             if t and t not in GENERIC_MODEL_TOKENS]
        generation_ok = (bool(generation_tokens) and all(t in tokens for t in generation_tokens)
                         and any(len(t) >= 2 for t in generation_tokens))
        # A specific generation code (F30, W205, E210 ...) must be in the source too, so a
        # generic model name never picks one generation of several. When the brand and the
        # model phrase identify exactly one catalog vehicle (a single generation in the
        # catalog) and the model is a word (not a number) that the source itself carries
        # (its model phrase or every model token), the generation is determined by that
        # single catalog entry and the match is recorded with that evidence.
        unique_generation = False
        if generation_tokens and not generation_ok:
            shared: list[dict[str, Any]] = []
            index = catalog_identity_index(catalog)
            for token in brand_hits:
                shared.extend(index.get((token, tuple(model_phrase)), []))
            if (len(shared) == 1 and any(t.isalpha() and len(t) >= 4 for t in model_distinct)
                    and not any(t.isdigit() for t in model_distinct)
                    and (phrase_ok or tokens_ok)):
                unique_generation = True
            else:
                continue
        if not (strong_model or generation_ok or unique_generation):
            continue
        if year is not None:
            years = parse_year_range(str(vehicle.get("model_years") or ""))
            if years is not None and not (years[0] <= year <= years[1]):
                continue
        evidence = ["brand tokens in source: " + ", ".join(brand_hits),
                    "source name: " + str(name_text)]
        if phrase_ok:
            evidence.append("model phrase in source: " + " ".join(model_phrase))
        elif tokens_ok:
            evidence.append("model tokens in source: " + ", ".join(model_distinct))
        if generation_ok:
            evidence.append("generation tokens in source: " + ", ".join(generation_tokens))
        if unique_generation:
            evidence.append("only one catalog vehicle has this brand and model phrase: "
                            + str(vehicle.get("vehicle_id")) + f" (generation {vehicle.get('generation')}); "
                            "generation code not in the source")
        if year is not None:
            evidence.append(f"model year {year} in the source"
                            + (f", within catalog years {vehicle.get('model_years')}" if vehicle.get("model_years") else ""))
        if path_text:
            evidence.append("source path: " + str(path_text))
        return vehicle, evidence
    return None, []


def parse_year_range(text: str) -> tuple[int, int] | None:
    """Read the catalog's model_years ('2011-2019', '2017-') into an inclusive range."""
    match = re.search(r"(19\d{2}|20\d{2})\s*[-–]\s*((?:19|20)\d{2})?", str(text or ""))
    if not match:
        year = re.search(r"(19\d{2}|20\d{2})", str(text or ""))
        return (int(year.group(1)), int(year.group(1))) if year else None
    start = int(match.group(1))
    end = int(match.group(2)) if match.group(2) else datetime.now(timezone.utc).year + 1
    return (start, end)


def year_from_name(text: str) -> int | None:
    match = re.search(r"(?<!\d)(19[5-9]\d|20[0-3]\d)(?!\d)", str(text or ""))
    return int(match.group(1)) if match else None


def readme_licence_for(readme_text: str, filename: str) -> tuple[str, str] | None:
    """A per-file licence statement in a README.md (one model per table row).

    The line must carry a licence marker and share the file's own identity tokens
    (not generic words such as free/model/car): two shared tokens, or all of the
    file's distinctive tokens except its year. Never reads a licence from another
    model's row.
    """
    if not readme_text:
        return None
    stem_tokens = {t for t in path_tokens(filename)
                   if t not in GENERIC_MODEL_TOKENS and t not in {"free", "glb", "gltf", "obj", "stl"}}
    if not stem_tokens:
        return None
    distinctive = {t for t in stem_tokens if not (t.isdigit() and len(t) == 4)}
    for line in str(readme_text).splitlines():
        low = line.lower()
        licence = None
        for marker, mapped in README_LICENCE_MARKERS:
            if marker in low:
                licence = mapped
                break
        if not licence:
            continue
        line_tokens = set(path_tokens(line)) | {t for t in re.split(r"[^a-z0-9]+", low) if t}
        shared = stem_tokens & line_tokens
        if len(shared) < 2:
            continue
        if not distinctive or distinctive <= line_tokens or len(distinctive & line_tokens) >= 2:
            return licence, line.strip()[:240]
    return None


def read_readme(full_name: str, branch: str, headers: dict[str, str] | None = None) -> str:
    """Fetch README.md (or readme.md) from a repository; empty string when absent."""
    for name in ("README.md", "readme.md"):
        try:
            raw = fetch_bytes(f"https://raw.githubusercontent.com/{full_name}/"
                              f"{urllib.parse.quote(branch)}/{name}", headers=headers, retries=1)
        except Exception:  # noqa: BLE001
            continue
        try:
            return raw.decode("utf-8", errors="replace")[:400000]
        except Exception:  # noqa: BLE001
            continue
    return ""


def mesh_to_glb(positions: list[float], indices: list[int], name: str) -> bytes:
    """Pack one triangle mesh into a valid glTF 2.0 GLB (used for OBJ / STL conversion)."""
    if not positions or len(positions) % 3 or not indices:
        raise ValueError("mesh has no triangles")
    vertex_count = len(positions) // 3
    big = vertex_count > 65535
    pos = struct.pack("<%df" % len(positions), *positions)
    idx = struct.pack("<%dI" % len(indices), *indices) if big else struct.pack("<%dH" % len(indices), *indices)
    while len(pos) % 4:
        pos += b"\x00"
    binary = pos + idx
    xs = positions[0::3]
    ys = positions[1::3]
    zs = positions[2::3]
    gltf = {
        "asset": {"version": "2.0", "generator": "Global-Automotive-3D-Assets collector mesh_to_glb"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": name}],
        "meshes": [{"name": name, "primitives": [
            {"attributes": {"POSITION": 0}, "indices": 1, "mode": 4}]}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": vertex_count, "type": "VEC3",
             "min": [min(xs), min(ys), min(zs)], "max": [max(xs), max(ys), max(zs)]},
            {"bufferView": 1, "componentType": 5125 if big else 5123, "count": len(indices), "type": "SCALAR"},
        ],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(pos)},
            {"buffer": 0, "byteOffset": len(pos), "byteLength": len(idx)},
        ],
        "buffers": [{"uri": "data:application/octet-stream;base64,"
                            + base64.b64encode(binary).decode("ascii"), "byteLength": len(binary)}],
    }
    return gltf_to_glb(json.dumps(gltf).encode("utf-8"), "https://example.org/", lambda uri: b"")


def obj_to_glb(data: bytes, name: str = "obj_model") -> bytes:
    """Convert a Wavefront OBJ (vertices and faces only) to a GLB triangle mesh."""
    text = data.decode("utf-8", errors="replace")
    vertices: list[tuple[float, float, float]] = []
    indices: list[int] = []
    for line in text.splitlines():
        parts = line.strip().split()
        if not parts:
            continue
        if parts[0] == "v" and len(parts) >= 4:
            try:
                vertices.append((float(parts[1]), float(parts[2]), float(parts[3])))
            except ValueError:
                continue
        elif parts[0] == "f" and len(parts) >= 4:
            face: list[int] = []
            for corner in parts[1:]:
                head = corner.split("/")[0]
                try:
                    index = int(head)
                except ValueError:
                    continue
                index = index - 1 if index > 0 else len(vertices) + index
                if 0 <= index < len(vertices):
                    face.append(index)
            for i in range(1, len(face) - 1):
                indices.extend([face[0], face[i], face[i + 1]])
    if not indices:
        raise ValueError("OBJ has no faces")
    used = sorted(set(indices))
    remap = {old: new for new, old in enumerate(used)}
    positions: list[float] = []
    for old in used:
        positions.extend(vertices[old])
    return mesh_to_glb(positions, [remap[i] for i in indices], name)


def stl_to_glb(data: bytes, name: str = "stl_model") -> bytes:
    """Convert a binary or ASCII STL to a GLB triangle mesh."""
    positions: list[float] = []
    indices: list[int] = []
    if len(data) >= 84:
        count = struct.unpack_from("<I", data, 80)[0]
        if count and 84 + count * 50 == len(data):
            for i in range(count):
                base = 84 + i * 50 + 12
                values = struct.unpack_from("<9f", data, base)
                start = len(positions) // 3
                positions.extend(values)
                indices.extend([start, start + 1, start + 2])
            return mesh_to_glb(positions, indices, name)
    text = data.decode("utf-8", errors="replace")
    for line in text.splitlines():
        parts = line.strip().split()
        if len(parts) >= 4 and parts[0].lower() == "vertex":
            try:
                positions.extend([float(parts[1]), float(parts[2]), float(parts[3])])
            except ValueError:
                continue
    if not positions or len(positions) % 9:
        raise ValueError("STL has no triangles")
    for i in range(len(positions) // 9):
        start = i * 3
        indices.extend([start, start + 1, start + 2])
    return mesh_to_glb(positions, indices, name)


def store_partial_glb(ledger: dict[str, Any], *, source: str, source_key: str, path_in_source: str,
                      data: bytes, verdict: dict[str, Any], licence: str, licence_basis: str,
                      source_url: str, source_page: str, run_id: str, date: str) -> int:
    """Store a partial vehicle GLB outside the main collection (it is not complete)."""
    sha = sha256_of_bytes(data)
    partial = ledger.setdefault("partial_models", [])
    if any(str(p.get("sha256")) == sha for p in partial):
        return 0
    directory = PARTIAL_ASSETS / slug(source) / slug(source_key)
    directory.mkdir(parents=True, exist_ok=True)
    stem = path_in_source.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    path = directory / f"{slug(stem)}.glb"
    path.write_bytes(data)
    evidence = verdict.get("evidence") or {}
    entry = {
        "partial_id": f"{slug(source)}-{slug(source_key)}-{slug(stem)}",
        "file": rel(path),
        "sha256": sha,
        "bytes": len(data),
        "classification": "partial_vehicle",
        "triangles": evidence.get("triangles"),
        "meshes": evidence.get("meshes"),
        "nodes": evidence.get("nodes"),
        "materials": evidence.get("materials"),
        "textures": evidence.get("textures"),
        "licence": licence,
        "licence_basis": licence_basis,
        "source": source,
        "source_key": source_key,
        "source_path": path_in_source,
        "source_url": source_url,
        "source_page": source_page,
        "evidence": verdict.get("reason"),
        "acquired_on": date,
        "run_id": run_id,
    }
    partial.append(entry)
    write_json(directory / "metadata.json", {
        "schema_version": "1.0",
        "note": "Partial vehicle model: a vehicle-like GLB that failed the complete-vehicle rule (under "
                f"{MIN_TRIANGLES} triangles). It is kept outside the main collection and is never counted "
                "as a verified complete vehicle.",
        **entry,
    })
    return len(data)


def acquire_partial_from_rejections(catalog: dict[str, Any], ledger: dict[str, Any], discovery: dict[str, Any], *,
                                    limit: int, max_bytes: int, max_file_bytes: int, run_id: str,
                                    date: str) -> tuple[int, int, int]:
    """Re-check the rejected candidates with the current classifier (bounded).

    Each rejection of a discovery source is downloaded once more and classified again:
    a vehicle-like GLB under the complete-vehicle rule is stored as a partial model in
    assets/vehicles_partial/; a GLB that is a complete vehicle is recorded as a duplicate
    of a stored complete vehicle (same SHA-256) or stored as a new complete vehicle; any
    other result stays a rejection with the re-classification recorded.
    Returns (partial models stored, complete vehicles recovered, bytes written).
    """
    shas = known_shas(ledger)
    makers, _ = catalog_maps(catalog)
    makers = source_makers(makers)
    partial_stored = 0
    complete_stored = 0
    bytes_used = 0
    checked = 0
    for rejection in list(ledger.get("rejections") or []):
        if checked >= limit or bytes_used >= max_bytes:
            break
        if rejection.get("reclassified") or rejection.get("resolved"):
            continue
        source = str(rejection.get("source") or "")
        asset_id = str(rejection.get("asset_id") or "")
        if source not in {"github_discovered_vehicles", "huggingface_datasets"}:
            continue
        url = ""
        owner = ""
        source_key = ""
        path_in_source = ""
        source_page = ""
        licence = ""
        licence_basis = ""
        if source == "github_discovered_vehicles" and asset_id.startswith("github:"):
            full_name, _, path_in_source = asset_id[len("github:"):].partition(":")
            owner = full_name.partition("/")[0]
            entry = (discovery.get("github_repositories") or {}).get(full_name) or {}
            branch = str(entry.get("branch") or "main")
            licence = str(entry.get("licence") or "")
            spdx = str(entry.get("licence_spdx") or "")
            if not licence:
                continue
            licence_basis = f"repository licence file as reported by the GitHub API ({spdx})"
            url = (f"https://raw.githubusercontent.com/{full_name}/{urllib.parse.quote(branch)}/"
                   f"{urllib.parse.quote(path_in_source)}")
            source_page = (f"https://github.com/{full_name}/blob/{urllib.parse.quote(branch)}/"
                           f"{urllib.parse.quote(path_in_source)}")
            source_key = full_name.partition("/")[2] or full_name
        elif source == "huggingface_datasets" and asset_id.startswith("huggingface:"):
            dataset_id, _, path_in_source = asset_id[len("huggingface:"):].partition(":")
            entry = (discovery.get("huggingface_datasets") or {}).get(dataset_id) or {}
            licence = str(entry.get("licence") or "")
            licence_tag = str(entry.get("licence_tag") or "")
            if not licence:
                continue
            licence_basis = f"Hugging Face dataset licence tag (license:{licence_tag})"
            url = (f"https://huggingface.co/datasets/{dataset_id}/resolve/main/"
                   f"{urllib.parse.quote(path_in_source)}")
            source_page = f"https://huggingface.co/datasets/{dataset_id}/blob/main/{urllib.parse.quote(path_in_source)}"
            source_key = dataset_id.replace("/", "-")
        if not url or not path_in_source:
            continue
        try:
            data = fetch_bytes(url)
        except Exception as exc:  # noqa: BLE001
            ledger.setdefault("errors", []).append({"stage": "rejection_download", "asset_id": asset_id,
                                                    "error": str(exc)})
            continue
        if not data or len(data) > max_file_bytes:
            continue
        if path_in_source.lower().endswith(".gltf"):
            try:
                base = url.rsplit("/", 1)[0] + "/"
                data = gltf_to_glb(data, base, lambda uri, b=base: fetch_bytes(urllib.parse.urljoin(b, uri)))
            except Exception as exc:  # noqa: BLE001
                ledger.setdefault("errors", []).append({"stage": "rejection_convert", "asset_id": asset_id,
                                                        "error": str(exc)})
                continue
        checked += 1
        stem = path_in_source.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        model_name = discovered_model_name(stem)
        verdict = classify_glb_asset(data, f"{path_in_source} {model_name}")
        cls = verdict.get("classification")
        rejection["reclassified"] = {"classification": cls, "reason": verdict.get("reason"),
                                     "checked_on": date}
        source_stats = ledger["sources"].setdefault(source, {})
        if cls == "partial_vehicle":
            size = store_partial_glb(ledger, source=source, source_key=source_key,
                                     path_in_source=path_in_source, data=data, verdict=verdict,
                                     licence=licence, licence_basis=licence_basis, source_url=url,
                                     source_page=source_page, run_id=run_id, date=date)
            if size:
                partial_stored += 1
                bytes_used += size
                source_stats["partial_vehicles"] = int(source_stats.get("partial_vehicles") or 0) + 1
                source_stats["bytes"] = int(source_stats.get("bytes") or 0) + size
                rejection["resolved"] = "stored_as_partial_model"
            continue
        if cls != "complete_vehicle":
            continue
        sha = sha256_of_bytes(data)
        if sha in shas:
            owner_vid = next((vid for vid, rec in ledger["vehicles"].items()
                              if isinstance(rec.get("glb"), dict) and rec["glb"].get("sha256") == sha), None)
            rejection["resolved"] = "duplicate_of_stored_complete_vehicle"
            rejection["stored_as"] = owner_vid
            continue
        catalog_vehicle, match_evidence = catalog_match(
            catalog, name_text=f"{model_name} {stem}", path_text=f"{source_key} {path_in_source}")
        match_info = None
        if catalog_vehicle is not None:
            identity = identity_from_catalog(catalog_vehicle, makers, catalog)
            match_info = {"basis": "source_name_brand_and_model_tokens", "confidence": "medium",
                          "evidence": match_evidence}
        else:
            identity = discovered_identity(
                catalog, "gh" if source == "github_discovered_vehicles" else "hf", makers,
                maker_id=(maker_for_source(owner, source_key, makers)
                          if source == "github_discovered_vehicles" else "unbranded"),
                source_key=source_key, path=path_in_source, model_name=model_name,
                source_url=url, source_page=source_page)
        status, stored = store_discovered_glb(
            ledger, identity=identity, data=data, info=verdict["evidence"], licence=licence,
            licence_basis=licence_basis, source=source, asset_id=asset_id, source_url=url,
            source_page=source_page, run_id=run_id, date=date, shas=shas)
        if status == "stored":
            complete_stored += 1
            bytes_used += stored
            shas.add(sha)
            source_stats["downloaded"] = int(source_stats.get("downloaded") or 0) + 1
            source_stats["bytes"] = int(source_stats.get("bytes") or 0) + stored
            source_stats["reclassified_complete"] = int(source_stats.get("reclassified_complete") or 0) + 1
            if match_info:
                ledger["vehicles"][identity["vehicle_id"]]["glb"]["match"] = match_info
            rejection["resolved"] = "stored_as_complete_vehicle"
            rejection["stored_as"] = identity["vehicle_id"]
        elif status == "duplicate":
            rejection["resolved"] = "duplicate_of_stored_complete_vehicle"
    return partial_stored, complete_stored, bytes_used


def build_mapping(catalog: dict[str, Any], ledger: dict[str, Any]) -> dict[str, Any]:
    """Verify the asset-to-vehicle mapping of every complete GLB and write data/collection/mapping.json."""
    makers, _ = catalog_maps(catalog)
    catalog_ids = set()
    for vehicle in catalog.get("vehicles") or []:
        catalog_ids.add(str(identity_from_catalog(vehicle, makers, catalog)["vehicle_id"]))
    entries: list[dict[str, Any]] = []
    unmatched: list[dict[str, Any]] = []
    by_model: dict[str, list[str]] = {}
    for vid in sorted(ledger["vehicles"]):
        record = ledger["vehicles"][vid]
        glb = record.get("glb")
        if not isinstance(glb, dict):
            continue
        identity = record.get("identity") or {}
        in_catalog = vid in catalog_ids
        match = glb.get("match") if isinstance(glb.get("match"), dict) else None
        if in_catalog:
            basis = str((match or {}).get("basis") or "catalog_identity")
            confidence = str((match or {}).get("confidence") or "catalog_identity")
            evidence = list((match or {}).get("evidence") or [])
            if not evidence:
                evidence = [f"catalog vehicle {vid}",
                            f"catalog fields: {identity.get('brand')} {identity.get('model')} "
                            f"{identity.get('generation')}"]
            evidence.append(f"source: {glb.get('source')}")
            if glb.get("asset_id"):
                evidence.append(f"asset: {glb.get('asset_id')}")
        else:
            basis = "source_asset_identity"
            confidence = "source_derived"
            evidence = [f"source: {glb.get('source')}",
                        f"source url: {glb.get('source_url')}"]
            if glb.get("asset_id"):
                evidence.append(f"asset: {glb.get('asset_id')}")
            evidence.append(f"identity: {identity.get('brand')} {identity.get('model')} "
                            f"(from the source asset, not from the catalog)")
        entry = {
            "vehicle_id": vid,
            "catalog_vehicle": in_catalog,
            "asset_class": "production_vehicle" if in_catalog else "generic_vehicle",
            "brand": identity.get("brand"),
            "model": identity.get("model"),
            "generation": identity.get("generation"),
            "model_years": identity.get("model_years"),
            "glb": {
                "file": glb.get("file"),
                "sha256": glb.get("sha256"),
                "bytes": glb.get("bytes"),
                "triangles": glb.get("triangles"),
                "meshes": glb.get("meshes"),
                "licence": glb.get("licence"),
                "source": glb.get("source"),
                "source_url": glb.get("source_url"),
                "asset_id": glb.get("asset_id"),
            },
            "match": {"basis": basis, "confidence": confidence, "evidence": evidence},
        }
        entries.append(entry)
        if not in_catalog:
            unmatched.append(entry)
        key = " ".join(sorted(t for t in path_tokens(f"{identity.get('brand')} {identity.get('model')}")
                              if t and t not in GENERIC_MODEL_TOKENS))
        if key:
            by_model.setdefault(key, []).append(vid)
    duplicate_groups = [{"model_tokens": key, "vehicles": vids} for key, vids in sorted(by_model.items())
                        if len(vids) > 1]
    catalog_with_glb = sorted({e["vehicle_id"] for e in entries if e["catalog_vehicle"]})
    catalog_matches = [e for e in entries if e["catalog_vehicle"]]
    mapping = {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Collection/collect_vehicles.py",
        "note": "Verified asset-to-vehicle mapping of the complete GLB collection. Every complete GLB is listed "
                "once with the vehicle it belongs to and the basis of that match: 'catalog_identity' or "
                "'source_name_brand_and_model_tokens' (a catalog vehicle matched on its brand and model tokens in "
                "the source's own name), or 'source_asset_identity' (a vehicle whose identity comes from the "
                "source asset itself, not from the curated catalog). A catalog match is a production vehicle; "
                "every other complete GLB is a generic vehicle. No GLB is assigned on one weak word.",
        "counts": {
            "glb_records": len(entries),
            "catalog_glb_records": len(catalog_matches),
            "production_vehicle_glbs": len(catalog_matches),
            "generic_vehicle_glbs": len(entries) - len(catalog_matches),
            "unmatched_catalog_glbs": len(unmatched),
            "catalog_vehicles": len(catalog_ids),
            "catalog_vehicles_with_glb": len(catalog_with_glb),
            "catalog_vehicles_without_glb": len(catalog_ids) - len(catalog_with_glb),
            "partial_models": len(ledger.get("partial_models") or []),
            "possible_duplicate_models": len(duplicate_groups),
        },
        "entries": entries,
        "catalog_matches": catalog_matches,
        "unmatched_catalog_glbs": unmatched,
        "possible_duplicate_models": duplicate_groups,
        "catalog_vehicles_without_glb": sorted(catalog_ids - set(catalog_with_glb)),
    }
    write_json(MAPPING_PATH, mapping)
    return mapping


def _fetch_jobs(jobs: list[dict[str, Any]]) -> dict[str, tuple[bytes | None, str | None, bool]]:
    """Fetch the bytes of a bounded batch of candidates in parallel (bounded workers)."""
    results: dict[str, tuple[bytes | None, str | None, bool]] = {}

    def one(job: dict[str, Any]) -> tuple[bytes | None, str | None, bool]:
        try:
            raw = fetch_bytes(job["url"], headers=job.get("headers"))
        except Exception as exc:  # noqa: BLE001
            return None, f"{type(exc).__name__}: {exc}", False
        low = str(job["path"]).lower()
        if low.endswith(".glb"):
            return raw, None, False
        try:
            if low.endswith(".gltf"):
                base = job["url"].rsplit("/", 1)[0] + "/"
                converted = gltf_to_glb(raw, base,
                                        lambda uri: fetch_bytes(urllib.parse.urljoin(base, uri),
                                                                headers=job.get("headers")))
                return converted, None, True
            if low.endswith(".obj"):
                return obj_to_glb(raw), None, True
            if low.endswith(".stl"):
                return stl_to_glb(raw), None, True
        except Exception as exc:  # noqa: BLE001
            return None, f"conversion failed: {type(exc).__name__}: {exc}", False
        return raw, None, False

    if not jobs:
        return results
    with ThreadPoolExecutor(max_workers=max(1, min(DISCOVER_WORKERS, len(jobs)))) as pool:
        futures = {pool.submit(one, job): job for job in jobs}
        for future in as_completed(futures):
            job = futures[future]
            try:
                results[job["path"]] = future.result()
            except Exception as exc:  # noqa: BLE001
                results[job["path"]] = (None, f"{type(exc).__name__}: {exc}", False)
    return results


def acquire_github_discovered(catalog: dict[str, Any], ledger: dict[str, Any], discovery: dict[str, Any], *,
                              limit: int, max_bytes: int, max_file_bytes: int, run_id: str,
                              date: str) -> tuple[int, int]:
    stats = ledger["sources"]["github_discovered_vehicles"]
    shas = known_shas(ledger)
    makers, _ = catalog_maps(catalog)
    makers = source_makers(makers)
    headers = github_headers()
    downloaded = 0
    bytes_used = 0
    seen_repos: set[str] = set()
    car_names: dict[str, Any] = {}
    readmes: dict[str, str] = {}

    def read_car_name(full_name: str, branch: str, directory: str) -> Any:
        key = f"{full_name}:{directory}"
        if key in car_names:
            return car_names[key]
        value = None
        for marker in ("car.json", "vehicle.json"):
            try:
                doc = fetch_json(f"https://raw.githubusercontent.com/{full_name}/"
                                 f"{urllib.parse.quote(branch)}/{urllib.parse.quote(directory + '/' + marker)}",
                                 retries=1)
            except Exception:  # noqa: BLE001
                continue
            if isinstance(doc, dict):
                value = doc.get("carName") or doc.get("name") or doc.get("model")
                if value:
                    break
        car_names[key] = value
        return value

    exact_queries, broad_queries = catalog_search_queries(catalog, ledger)
    catalog_queries = exact_queries + broad_queries
    all_queries = catalog_queries + [q for q in list(GITHUB_SEARCH_QUERIES) + list(CATALOG_GLB_QUERIES)
                                     if q not in catalog_queries]
    repos_scanned = 0
    for query in all_queries:
        if downloaded >= limit or bytes_used >= max_bytes or repos_scanned >= GITHUB_MAX_REPO_SCANS:
            break
        per_query = (GITHUB_CATALOG_REPO_LIMIT
                     if query in catalog_queries or query in CATALOG_GLB_QUERIES else 10)
        stats["search_queries"] += 1
        try:
            doc = fetch_json(f"{GITHUB_API}/search/repositories?" + urllib.parse.urlencode(
                {"q": query, "per_page": str(per_query), "sort": "updated"}), headers=headers)
        except Exception as exc:  # noqa: BLE001
            stats["failed"] += 1
            ledger.setdefault("errors", []).append({"stage": "github_search", "query": query, "error": str(exc)})
            continue
        time.sleep(2.0)
        items = doc.get("items") if isinstance(doc, dict) else None
        # A production car repository may not use the word glb in its name or description
        # (e.g. a configurator described as GLTF), and a generation code may not be indexed.
        # When the `glb` query finds nothing, the same catalog term is retried once without
        # `glb`, then without its generation words, still on public search only.
        if not items and query in catalog_queries and query.endswith(" glb"):
            base = query[:-4].strip()
            alternatives = [base]
            for broad_q in broad_queries:
                broad_base = broad_q[:-4].strip() if broad_q.endswith(" glb") else broad_q
                if base.startswith(broad_base + " ") and broad_base not in alternatives:
                    alternatives.append(broad_base)
                    break
            for alternative in alternatives:
                stats["search_queries"] += 1
                try:
                    doc = fetch_json(f"{GITHUB_API}/search/repositories?" + urllib.parse.urlencode(
                        {"q": alternative, "per_page": str(per_query), "sort": "updated"}),
                        headers=headers)
                    time.sleep(2.0)
                    items = doc.get("items") if isinstance(doc, dict) else None
                except Exception as exc:  # noqa: BLE001
                    ledger.setdefault("errors", []).append({"stage": "github_search_fallback",
                                                            "query": query, "error": str(exc)})
                    items = None
                if items:
                    break
        for item in (items or [])[:per_query]:
            if (downloaded >= limit or bytes_used >= max_bytes
                    or repos_scanned >= GITHUB_MAX_REPO_SCANS):
                break
            if not isinstance(item, dict):
                continue
            full_name = str(item.get("full_name") or "")
            if not full_name or full_name in seen_repos or full_name == GITHUB_OWN_REPO:
                continue
            if repos_scanned >= GITHUB_MAX_REPO_SCANS:
                break
            seen_repos.add(full_name)
            stats["repositories"] += 1
            spdx = str(((item.get("license") or {}).get("spdx_id")) or "").lower()
            licence = GITHUB_LICENCE_MAP.get(spdx) or ""
            pushed_at = str(item.get("pushed_at") or "")
            cache_entry = discovery["github_repositories"].setdefault(full_name, {})
            if (cache_entry.get("rules_version") == GITHUB_RULES_VERSION
                    and cache_entry.get("status") in {"scanned", "rejected_licence"}
                    and cache_entry.get("pushed_at") == pushed_at
                    and cached_recently(cache_entry.get("checked"), date)):
                stats["skipped_cached"] += 1
                continue
            # Write the minimal cache row first, so a repository whose tree fetch fails
            # still has a well-formed entry with its checked date (it is rescanned later).
            cache_entry["full_name"] = full_name
            cache_entry["checked"] = date
            cache_entry["pushed_at"] = pushed_at
            cache_entry["status"] = "partial"
            repos_scanned += 1
            branch = str(item.get("default_branch") or "main")
            try:
                tree_doc = fetch_json(f"{GITHUB_API}/repos/{full_name}/git/trees/"
                                      f"{urllib.parse.quote(branch)}?recursive=1", headers=headers)
            except Exception as exc:  # noqa: BLE001
                stats["failed"] += 1
                ledger.setdefault("errors", []).append({"stage": "github_tree", "repository": full_name,
                                                        "error": str(exc)})
                continue
            time.sleep(0.5)
            if not isinstance(tree_doc, dict):
                stats["failed"] += 1
                continue
            blobs = {str(node.get("path")): node for node in (tree_doc.get("tree") or [])
                     if isinstance(node, dict) and node.get("type") == "blob" and node.get("path")}
            markers = marker_directories(blobs.keys())
            description = str(item.get("description") or "")
            candidates: list[tuple[str, dict[str, Any]]] = []
            for path, node in blobs.items():
                low = path.lower()
                if not low.endswith(CONVERTIBLE_EXTENSIONS):
                    continue
                kind = classify_candidate(path, markers)
                if kind == "rejected_part":
                    stats["rejected_part"] += 1
                    continue
                if kind == "vehicle":
                    candidates.append((path, node))
                    continue
                if kind == "skipped_not_automotive":
                    if path_tokens(path) & SKIP_TOKENS:
                        stats["rejected_irrelevant"] += 1
                    continue
                stem_hint = discovered_model_name(path.rsplit("/", 1)[-1].rsplit(".", 1)[0])
                vehicle_hit, _ = catalog_match(catalog, name_text=f"{stem_hint} {description}",
                                               path_text=f"{full_name} {path} {description}")
                if vehicle_hit is not None and candidate_path_supports_match(vehicle_hit, path):
                    candidates.append((path, node))
                elif path_tokens(path) & (VEHICLE_KEYWORDS | SKIP_TOKENS):
                    stats["rejected_irrelevant"] += 1

            def extension_rank(path: str) -> int:
                suffix = Path(path).suffix.lower()
                return CONVERTIBLE_EXTENSIONS.index(suffix) if suffix in CONVERTIBLE_EXTENSIONS else 9

            candidates.sort(key=lambda pair: (extension_rank(pair[0]), int(pair[1].get("size") or 0)))
            readme_text = ""
            if not licence:
                if full_name not in readmes:
                    readmes[full_name] = read_readme(full_name, branch, headers)
                readme_text = readmes[full_name]
            readme_hits = 0
            processed_before = 0
            if cache_entry.get("pushed_at") == pushed_at:
                processed_before = int(cache_entry.get("processed") or 0)
            admissible: list[tuple[str, dict[str, Any], int]] = []
            examined = 0
            first_job_index: int | None = None
            for offset, (path, node) in enumerate(candidates[processed_before:]):
                examined += 1
                size = int(node.get("size") or 0)
                if size > max_file_bytes:
                    stats["skipped_too_large"] += 1
                    continue
                if first_job_index is None:
                    first_job_index = processed_before + offset
                admissible.append((path, node, size))
                if len(admissible) >= 8:
                    break
            jobs = []
            for path, node, size in admissible:
                jobs.append({
                    "path": path, "node": node, "size": size,
                    "url": (f"https://raw.githubusercontent.com/{full_name}/{urllib.parse.quote(branch)}/"
                            f"{urllib.parse.quote(path)}"),
                    "headers": None,
                })
            fetched = _fetch_jobs(jobs)
            stored_here = 0
            handled = 0
            for job in jobs:
                if downloaded >= limit or bytes_used >= max_bytes:
                    break
                handled += 1
                stats["considered"] += 1
                path = job["path"]
                data, error, converted = fetched.get(path, (None, "not fetched", False))
                if data is None:
                    stats["failed"] += 1
                    ledger.setdefault("errors", []).append({"stage": "github_download", "repository": full_name,
                                                            "path": path, "error": error})
                    continue
                if bytes_used + len(data) > max_bytes:
                    continue
                asset_id = f"github:{full_name}:{path}"
                owner, _, repo = full_name.partition("/")
                directory = path.rsplit("/", 1)[0] if "/" in path else ""
                car_name = read_car_name(full_name, branch, directory) if directory in markers else None
                stem = path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
                model_name = discovered_model_name(stem, car_name)
                file_licence = licence
                file_basis = (f"repository licence file as reported by the GitHub API ({spdx})" if licence else "")
                if readme_text:
                    readme_hit = readme_licence_for(readme_text, path)
                    if readme_hit:
                        file_licence, readme_line = readme_hit
                        file_basis = f"README.md licence statement: {readme_line}"
                        readme_hits += 1
                if not file_licence:
                    stats["rejected_licence"] += 1
                    continue
                verdict = classify_glb_asset(data, f"{path} {model_name}")
                classification = verdict.get("classification")
                source_page = (f"https://github.com/{full_name}/blob/{urllib.parse.quote(branch)}/"
                               f"{urllib.parse.quote(path)}")
                licence_basis = file_basis
                if classification == "partial_vehicle":
                    size = store_partial_glb(ledger, source="github_discovered_vehicles", source_key=repo,
                                             path_in_source=path, data=data, verdict=verdict,
                                             licence=file_licence,
                                             licence_basis=licence_basis, source_url=job["url"],
                                             source_page=source_page, run_id=run_id, date=date)
                    if size:
                        stored_here += 1
                        bytes_used += size
                        stats["partial_vehicles"] = int(stats.get("partial_vehicles") or 0) + 1
                        stats["bytes"] += size
                    continue
                if classification != "complete_vehicle":
                    stats["rejected_incomplete_model"] += 1
                    ledger.setdefault("rejections", []).append({"asset_id": asset_id,
                                                                "source": "github_discovered_vehicles",
                                                                "classification": classification,
                                                                "reason": verdict.get("reason")})
                    continue
                info = verdict["evidence"]
                catalog_vehicle, match_evidence = catalog_match(
                    catalog, name_text=f"{model_name} {stem} {description}",
                    path_text=f"{full_name} {path} {description}")
                if catalog_vehicle is not None and not candidate_path_supports_match(catalog_vehicle, path):
                    catalog_vehicle, match_evidence = None, []
                match_info = None
                if catalog_vehicle is not None:
                    identity = identity_from_catalog(catalog_vehicle, makers, catalog)
                    match_info = {"basis": "source_name_brand_and_model_tokens", "confidence": "verified",
                                  "evidence": match_evidence + [f"licence: {file_licence} ({file_basis})"]}
                else:
                    identity = discovered_identity(
                        catalog, "gh", makers, maker_id=maker_for_source(owner, repo, makers), source_key=repo,
                        path=path, model_name=model_name, source_url=job["url"], source_page=source_page)
                status, stored = store_discovered_glb(
                    ledger, identity=identity, data=data, info=info, licence=file_licence,
                    licence_basis=licence_basis,
                    source="github_discovered_vehicles", asset_id=asset_id, source_url=job["url"],
                    source_page=source_page, run_id=run_id, date=date, shas=shas)
                if status == "duplicate":
                    stats["skipped_duplicate"] += 1
                    continue
                if status == "existing":
                    stats["skipped_existing"] += 1
                    continue
                if match_info:
                    ledger["vehicles"][identity["vehicle_id"]]["glb"]["match"] = match_info
                    ledger["vehicles"][identity["vehicle_id"]]["glb"]["match_kind"] = "production_vehicle"
                downloaded += 1
                stored_here += 1
                bytes_used += stored
                stats["downloaded"] += 1
                stats["bytes"] += stored
                if converted:
                    stats["converted_from_gltf"] += 1
                preview_path = preview_for(path, blobs, IMAGE_MAX_BYTES)
                if preview_path:
                    try:
                        preview_data = fetch_bytes(
                            f"https://raw.githubusercontent.com/{full_name}/{urllib.parse.quote(branch)}/"
                            f"{urllib.parse.quote(preview_path)}", headers=headers)
                    except Exception as exc:  # noqa: BLE001
                        preview_data = b""
                        ledger.setdefault("errors", []).append({"stage": "github_preview", "repository": full_name,
                                                                "path": preview_path, "error": str(exc)})
                    if preview_data:
                        store_preview_bytes(
                            ledger, identity=identity, data=preview_data,
                            name=f"unclassified-{slug(preview_path.rsplit('/', 1)[-1].rsplit('.', 1)[0])}"
                                 f"{Path(preview_path).suffix.lower()}",
                            licence=file_licence,
                            licence_basis=file_basis,
                            source="github_discovered_vehicles",
                            asset_id=f"github:{full_name}:{preview_path}",
                            source_url=f"https://raw.githubusercontent.com/{full_name}/"
                                       f"{urllib.parse.quote(branch)}/{urllib.parse.quote(preview_path)}",
                            source_page=f"https://github.com/{full_name}/blob/{urllib.parse.quote(branch)}/"
                                        f"{urllib.parse.quote(preview_path)}",
                            run_id=run_id, date=date, shas=shas)
            next_index = (processed_before + examined if first_job_index is None
                          else first_job_index + handled)
            licensed = bool(licence or readme_hits)
            cache_entry.update({"full_name": full_name, "licence_spdx": spdx or None,
                                "licence": licence or ("README.md licence statement" if readme_hits else None),
                                "readme_licensed_files": readme_hits,
                                "pushed_at": pushed_at, "checked": date, "branch": branch,
                                "rules_version": GITHUB_RULES_VERSION,
                                "tree_sha": tree_doc.get("sha"), "vehicle_candidates": len(candidates),
                                "paths_in_tree": len(blobs), "processed": next_index, "downloaded": stored_here,
                                "status": ("rejected_licence" if not licensed
                                           else "scanned" if next_index >= len(candidates) else "partial")})
    return downloaded, bytes_used


def acquire_huggingface_discovered(catalog: dict[str, Any], ledger: dict[str, Any], discovery: dict[str, Any], *,
                                   limit: int, max_bytes: int, max_file_bytes: int, run_id: str,
                                   date: str) -> tuple[int, int]:
    stats = ledger["sources"]["huggingface_datasets"]
    shas = known_shas(ledger)
    makers, _ = catalog_maps(catalog)
    makers = source_makers(makers)
    downloaded = 0
    bytes_used = 0
    seen_datasets: set[str] = set()
    catalog_terms = catalog_search_terms(catalog, ledger, limit=CATALOG_HF_TERM_LIMIT)
    hf_terms = catalog_terms + [t for t in HF_SEARCH_TERMS if t not in catalog_terms]
    for term in hf_terms:
        if downloaded >= limit or bytes_used >= max_bytes or len(seen_datasets) >= 14:
            break
        stats["search_queries"] += 1
        try:
            items = fetch_json(f"{HF_API}/datasets?" + urllib.parse.urlencode({"search": term, "limit": "4"}))
        except Exception as exc:  # noqa: BLE001
            stats["failed"] += 1
            ledger.setdefault("errors", []).append({"stage": "huggingface_search", "term": term,
                                                    "error": str(exc)})
            continue
        time.sleep(0.5)
        for ds in (items if isinstance(items, list) else [])[:4]:
            if downloaded >= limit or bytes_used >= max_bytes or len(seen_datasets) >= 14:
                break
            if not isinstance(ds, dict):
                continue
            dataset_id = str(ds.get("id") or "")
            if not dataset_id or dataset_id in seen_datasets:
                continue
            seen_datasets.add(dataset_id)
            stats["datasets"] += 1
            licence_tag = None
            for tag in ds.get("tags") or []:
                if isinstance(tag, str) and tag.startswith("license:"):
                    licence_tag = tag.split(":", 1)[1].lower()
                    break
            licence = HF_LICENCE_MAP.get(licence_tag or "")
            sha = str(ds.get("sha") or "")
            entry = discovery["huggingface_datasets"].setdefault(dataset_id, {})
            readme_hf = ""
            if not licence:
                try:
                    readme_hf = fetch_bytes(f"https://huggingface.co/datasets/{dataset_id}/resolve/main/README.md",
                                            retries=1).decode("utf-8", errors="replace")[:400000]
                except Exception:  # noqa: BLE001
                    readme_hf = ""
                if not readme_hf:
                    stats["rejected_licence"] += 1
                    entry.update({"dataset": dataset_id, "licence_tag": licence_tag, "checked": date,
                                  "sha": sha, "status": "rejected_licence"})
                    continue
            if ds.get("gated") not in (None, False):
                stats["skipped_gated"] += 1
                entry.update({"dataset": dataset_id, "licence": licence or None,
                              "licence_tag": licence_tag, "checked": date, "sha": sha, "status": "gated"})
                continue
            if (entry.get("status") == "scanned" and entry.get("sha") == sha
                    and cached_recently(entry.get("checked"), date)):
                stats["skipped_cached"] += 1
                continue
            try:
                tree = fetch_json(f"{HF_API}/datasets/{dataset_id}/tree/main?recursive=true")
            except Exception as exc:  # noqa: BLE001
                stats["failed"] += 1
                ledger.setdefault("errors", []).append({"stage": "huggingface_tree", "dataset": dataset_id,
                                                        "error": str(exc)})
                continue
            time.sleep(0.5)
            files = {str(node.get("path")): node for node in (tree if isinstance(tree, list) else [])
                     if isinstance(node, dict) and str(node.get("path") or "")}
            markers = marker_directories(files.keys())
            candidates: list[tuple[str, dict[str, Any]]] = []
            for path, node in files.items():
                low = path.lower()
                if not low.endswith(CONVERTIBLE_EXTENSIONS):
                    continue
                kind = classify_candidate(path, markers)
                if kind == "rejected_part":
                    stats["rejected_part"] += 1
                    continue
                if kind == "vehicle":
                    candidates.append((path, node))
                    continue
                if kind == "skipped_not_automotive":
                    if path_tokens(path) & SKIP_TOKENS:
                        stats["rejected_irrelevant"] += 1
                    continue
                stem_hint = discovered_model_name(path.rsplit("/", 1)[-1].rsplit(".", 1)[0])
                vehicle_hit, _ = catalog_match(catalog, name_text=stem_hint,
                                               path_text=f"{dataset_id} {path}")
                if vehicle_hit is not None:
                    candidates.append((path, node))
                elif path_tokens(path) & (VEHICLE_KEYWORDS | SKIP_TOKENS):
                    stats["rejected_irrelevant"] += 1

            def hf_extension_rank(path: str) -> int:
                suffix = Path(path).suffix.lower()
                return CONVERTIBLE_EXTENSIONS.index(suffix) if suffix in CONVERTIBLE_EXTENSIONS else 9

            candidates.sort(key=lambda pair: (hf_extension_rank(pair[0]), int(pair[1].get("size") or 0)))
            readme_licensed = 0
            processed_before = 0
            if entry.get("sha") == sha:
                processed_before = int(entry.get("processed") or 0)
            jobs = []
            examined = 0
            first_job_index: int | None = None
            for offset, (path, node) in enumerate(candidates[processed_before:]):
                examined += 1
                size = int(node.get("size") or 0)
                if size > max_file_bytes:
                    stats["skipped_too_large"] += 1
                    continue
                if first_job_index is None:
                    first_job_index = processed_before + offset
                jobs.append({
                    "path": path, "size": size,
                    "url": (f"https://huggingface.co/datasets/{dataset_id}/resolve/main/"
                            f"{urllib.parse.quote(path)}"),
                    "headers": None,
                })
                if len(jobs) >= 8:
                    break
            fetched = _fetch_jobs(jobs)
            stored_here = 0
            handled = 0
            for job in jobs:
                if downloaded >= limit or bytes_used >= max_bytes:
                    break
                handled += 1
                stats["considered"] += 1
                path = job["path"]
                data, error, converted = fetched.get(path, (None, "not fetched", False))
                if data is None:
                    stats["failed"] += 1
                    ledger.setdefault("errors", []).append({"stage": "huggingface_download",
                                                            "dataset": dataset_id, "path": path, "error": error})
                    continue
                if bytes_used + len(data) > max_bytes:
                    continue
                asset_id = f"huggingface:{dataset_id}:{path}"
                stem = path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
                model_name = discovered_model_name(stem)
                file_licence = licence
                file_basis = (f"Hugging Face dataset licence tag (license:{licence_tag})" if licence else "")
                if readme_hf:
                    readme_hit = readme_licence_for(readme_hf, path)
                    if readme_hit:
                        file_licence, readme_line = readme_hit
                        file_basis = f"Hugging Face dataset README.md licence statement: {readme_line}"
                        readme_licensed += 1
                if not file_licence:
                    stats["rejected_licence"] += 1
                    continue
                verdict = classify_glb_asset(data, f"{path} {model_name}")
                classification = verdict.get("classification")
                source_page = f"https://huggingface.co/datasets/{dataset_id}/blob/main/{urllib.parse.quote(path)}"
                licence_basis = file_basis
                if classification == "partial_vehicle":
                    size = store_partial_glb(ledger, source="huggingface_datasets",
                                             source_key=dataset_id.replace("/", "-"), path_in_source=path,
                                             data=data, verdict=verdict, licence=file_licence,
                                             licence_basis=licence_basis, source_url=job["url"],
                                             source_page=source_page, run_id=run_id, date=date)
                    if size:
                        stored_here += 1
                        bytes_used += size
                        stats["partial_vehicles"] = int(stats.get("partial_vehicles") or 0) + 1
                        stats["bytes"] += size
                    continue
                if classification != "complete_vehicle":
                    stats["rejected_incomplete_model"] += 1
                    ledger.setdefault("rejections", []).append({"asset_id": asset_id,
                                                                "source": "huggingface_datasets",
                                                                "classification": classification,
                                                                "reason": verdict.get("reason")})
                    continue
                info = verdict["evidence"]
                catalog_vehicle, match_evidence = catalog_match(
                    catalog, name_text=f"{model_name} {stem}", path_text=f"{dataset_id} {path}")
                match_info = None
                if catalog_vehicle is not None:
                    identity = identity_from_catalog(catalog_vehicle, makers, catalog)
                    match_info = {"basis": "source_name_brand_and_model_tokens", "confidence": "verified",
                                  "evidence": match_evidence + [f"licence: {file_licence} ({file_basis})"]}
                else:
                    identity = discovered_identity(
                        catalog, "hf", makers, maker_id="unbranded", source_key=dataset_id.replace("/", "-"),
                        path=path, model_name=model_name, source_url=job["url"],
                        source_page=source_page)
                status, stored = store_discovered_glb(
                    ledger, identity=identity, data=data, info=info, licence=file_licence,
                    licence_basis=licence_basis,
                    source="huggingface_datasets", asset_id=asset_id, source_url=job["url"],
                    source_page=source_page, run_id=run_id, date=date, shas=shas)
                if status == "duplicate":
                    stats["skipped_duplicate"] += 1
                    continue
                if status == "existing":
                    stats["skipped_existing"] += 1
                    continue
                if match_info:
                    ledger["vehicles"][identity["vehicle_id"]]["glb"]["match"] = match_info
                    ledger["vehicles"][identity["vehicle_id"]]["glb"]["match_kind"] = "production_vehicle"
                downloaded += 1
                stored_here += 1
                bytes_used += stored
                stats["downloaded"] += 1
                stats["bytes"] += stored
                if converted:
                    stats["converted_from_gltf"] += 1
            next_index = (processed_before + examined if first_job_index is None
                          else first_job_index + handled)
            licensed = bool(licence or readme_licensed)
            entry.update({"dataset": dataset_id, "licence": licence or ("README.md licence statement" if readme_licensed else None),
                          "licence_tag": licence_tag, "readme_licensed_files": readme_licensed, "sha": sha,
                          "checked": date, "vehicle_candidates": len(candidates), "processed": next_index,
                          "downloaded": stored_here,
                          "status": ("rejected_licence" if not licensed
                                     else "scanned" if next_index >= len(candidates) else "partial")})
    return downloaded, bytes_used


def discover_sketchfab(catalog: dict[str, Any], ledger: dict[str, Any], discovery: dict[str, Any], *,
                        run_id: str, date: str, limit: int = SKETCHFAB_DOWNLOAD_LIMIT,
                        max_file_bytes: int = SKETCHFAB_MAX_FILE) -> tuple[int, int]:
    """Record Sketchfab's downloadable vehicle models (public API).

    Sketchfab requires an OAuth token to download a model. Without SKETCHFAB_TOKEN the
    candidates are only recorded in data/collection/discovery.json (no download, no
    login bypass); with a token, licence-compatible GLBs under the size limit are fetched.
    """
    stats = ledger["sources"]["sketchfab_discovered"]
    token = os.environ.get("SKETCHFAB_TOKEN") or ""
    shas = known_shas(ledger)
    makers, _ = catalog_maps(catalog)
    makers = source_makers(makers)
    downloaded = 0
    bytes_used = 0
    sketchfab_queries = catalog_search_terms(catalog, ledger, limit=CATALOG_SKETCHFAB_QUERY_LIMIT)
    sketchfab_queries += [q for q in SKETCHFAB_QUERIES if q not in sketchfab_queries]
    for query in sketchfab_queries:
        stats["search_queries"] += 1
        try:
            doc = fetch_json(f"{SKETCHFAB_API}/search?" + urllib.parse.urlencode(
                {"type": "models", "downloadable": "true", "q": query, "count": "8", "sort_by": "-likeCount"}))
        except Exception as exc:  # noqa: BLE001
            stats["failed"] += 1
            ledger.setdefault("errors", []).append({"stage": "sketchfab_search", "query": query,
                                                    "error": str(exc)})
            continue
        time.sleep(0.5)
        for item in (doc.get("results") if isinstance(doc, dict) else None) or []:
            if not isinstance(item, dict):
                continue
            uid = str(item.get("uid") or "")
            if not uid:
                continue
            label = str((item.get("license") or {}).get("label") or "")
            licence = SKETCHFAB_LICENCE_MAP.get(label)
            archives = item.get("archives") if isinstance(item.get("archives"), dict) else {}
            glb_info = archives.get("glb") if isinstance(archives.get("glb"), dict) else {}
            size = int(glb_info.get("size") or 0)
            downloadable = bool(item.get("isDownloadable"))
            entry = discovery["sketchfab_models"].setdefault(uid, {"first_seen": date})
            entry.update({"uid": uid, "name": item.get("name"), "licence_label": label or None,
                          "licence": licence, "downloadable": downloadable,
                          "viewer_url": item.get("viewerUrl"), "glb_bytes": size or None, "checked": date})
            item_name = str(item.get("name") or "")
            tags_text = " ".join(str(tag.get("name") or "") for tag in (item.get("tags") or [])
                                 if isinstance(tag, dict))
            catalog_hit, catalog_hit_evidence = catalog_match(
                catalog, name_text=f"{item_name} {tags_text}", path_text=item_name)
            entry["catalog_vehicle_id"] = catalog_hit.get("vehicle_id") if catalog_hit else None
            if catalog_hit:
                entry["catalog_match_evidence"] = catalog_hit_evidence
                entry["search_term"] = query
            if entry.get("vehicle_id"):
                continue
            if not downloadable:
                entry["status"] = "not_downloadable"
                continue
            if not licence:
                entry["status"] = "licence_not_compatible"
                continue
            if not size or size > max_file_bytes:
                entry["status"] = "over_size_limit"
                continue
            entry["status"] = "candidate"
            if not token or downloaded >= limit:
                continue
            try:
                info_doc = fetch_json(f"{SKETCHFAB_API}/models/{uid}/download",
                                      headers={"Authorization": f"Token {token}"}, retries=1)
            except Exception as exc:  # noqa: BLE001
                stats["failed"] += 1
                ledger.setdefault("errors", []).append({"stage": "sketchfab_download_info", "uid": uid,
                                                        "error": str(exc)})
                continue
            url = ""
            if isinstance(info_doc, dict):
                for key in ("glb", "gltf"):
                    node = info_doc.get(key)
                    if isinstance(node, dict) and node.get("url"):
                        url = str(node["url"])
                        break
            if not url.startswith("https://"):
                stats["failed"] += 1
                continue
            try:
                data = fetch_bytes(url)
            except Exception as exc:  # noqa: BLE001
                stats["failed"] += 1
                ledger.setdefault("errors", []).append({"stage": "sketchfab_download", "uid": uid,
                                                        "error": str(exc)})
                continue
            converted = False
            if data[:4] != b"glTF":
                try:
                    base = url.rsplit("/", 1)[0] + "/"
                    data = gltf_to_glb(data, base, lambda uri, b=base: fetch_bytes(urllib.parse.urljoin(b, uri)))
                    converted = True
                except Exception as exc:  # noqa: BLE001
                    stats["failed"] += 1
                    ledger.setdefault("errors", []).append({"stage": "sketchfab_convert", "uid": uid,
                                                            "error": str(exc)})
                    continue
            ok, info, reason = glb_is_complete_vehicle(data)
            if not ok:
                stats["rejected_incomplete_model"] += 1
                ledger.setdefault("rejections", []).append({"asset_id": f"sketchfab:{uid}", "source": "sketchfab",
                                                            "reason": reason})
                continue
            name = str(item.get("name") or uid)
            user = item.get("user") if isinstance(item.get("user"), dict) else {}
            owner = str(user.get("username") or "unbranded")
            viewer = str(item.get("viewerUrl") or f"https://sketchfab.com/3d-models/{uid}")
            match_info = None
            if catalog_hit is not None:
                identity = identity_from_catalog(catalog_hit, makers, catalog)
                match_info = {"basis": "source_name_brand_and_model_tokens", "confidence": "verified",
                              "evidence": catalog_hit_evidence + [f"licence: {licence} "
                                                                  f"(Sketchfab licence label '{label}')"]}
            else:
                identity = discovered_identity(
                    catalog, "sketchfab", makers, maker_id=maker_for_source(owner, uid, makers),
                    source_key=uid, path=f"{uid}.glb", model_name=discovered_model_name(uid, name),
                    source_url=viewer, source_page=viewer)
            status, stored = store_discovered_glb(
                ledger, identity=identity, data=data, info=info, licence=licence,
                licence_basis=f"Sketchfab licence label '{label}'", source="sketchfab_discovered",
                asset_id=f"sketchfab:{uid}", source_url=viewer, source_page=viewer, run_id=run_id, date=date,
                shas=shas)
            if status != "stored":
                continue
            if match_info is not None:
                ledger["vehicles"][identity["vehicle_id"]]["glb"]["match"] = match_info
                ledger["vehicles"][identity["vehicle_id"]]["glb"]["match_kind"] = "production_vehicle"
            entry.update({"status": "downloaded", "vehicle_id": identity["vehicle_id"],
                          "converted_from_gltf": converted, "run_id": run_id, "downloaded_on": date})
            downloaded += 1
            bytes_used += stored
            stats["downloaded"] += 1
            stats["bytes"] += stored
            if converted:
                stats["converted_from_gltf"] = stats.get("converted_from_gltf", 0) + 1
    records = list(discovery["sketchfab_models"].values())
    stats["models_recorded"] = len(records)
    stats["compatible_licence_models"] = sum(1 for r in records if r.get("licence") and r.get("downloadable"))
    stats["not_downloaded"] = sum(1 for r in records if r.get("licence") and r.get("downloadable")
                                  and not r.get("vehicle_id"))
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


# Reviewed records kept beside the generated metadata: the provenance of a
# rejected GLB, a missing-3d-asset status. They are written by hand in the
# committed metadata.json, so regenerating the metadata must carry them over
# instead of discarding them.
CURATED_METADATA_KEYS = ("rejected_glb_model", "missing_3d_asset", "glb_rejection")


def metadata_for_write(identity: dict[str, Any], record: dict[str, Any],
                       metadata_path: Path) -> dict[str, Any]:
    """The generated metadata with any reviewed curated record preserved."""
    document = vehicle_metadata(identity, record)
    existing = load_json(metadata_path)
    if isinstance(existing, dict):
        for key in CURATED_METADATA_KEYS:
            if key in existing and key not in document:
                document[key] = existing[key]
    return document


def build_index(catalog: dict[str, Any], ledger: dict[str, Any]) -> dict[str, Any]:
    makers, _ = catalog_maps(catalog)
    # remove directories of vehicles that no longer exist in the ledger (never deletes files)
    for vid, record in ledger["vehicles"].items():
        identity = {**record["identity"], "vehicle_id": vid, "region": record["identity"].get("region")}
        directory = identity_dirs(identity)
        record["directory"] = rel(directory)
        record["metadata_path"] = rel(directory / "metadata.json")
        directory.mkdir(parents=True, exist_ok=True)
        write_json(directory / "metadata.json",
                   metadata_for_write(identity, record, directory / "metadata.json"))

    catalog_records = []
    for vehicle in catalog.get("vehicles") or []:
        identity = identity_from_catalog(vehicle, makers, catalog)
        record = vehicle_record(ledger, identity)
        directory = identity_dirs(identity)
        record["directory"] = rel(directory)
        record["metadata_path"] = rel(directory / "metadata.json")
        directory.mkdir(parents=True, exist_ok=True)
        write_json(directory / "metadata.json",
                   metadata_for_write(identity, record, directory / "metadata.json"))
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
            "glb": ({k: record["glb"].get(k) for k in ("file", "licence", "licence_basis", "sha256", "bytes",
                                                        "nodes", "meshes", "triangles", "source", "source_url",
                                                        "source_page", "asset_id", "match_kind")}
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
        "rejected_incomplete_models": sum(1 for r in (ledger.get("rejections") or [])
                                          if not r.get("resolved")),
        "resolved_rejections": sum(1 for r in (ledger.get("rejections") or []) if r.get("resolved")),
        "image_bytes": sum(int(i.get("bytes") or 0) for i in images),
        "glb_bytes": sum(int(g.get("bytes") or 0) for g in glbs),
        "real_photographs": sum(1 for i in images if i.get("source") == "wikimedia_commons"),
        "preview_images": sum(1 for i in images if i.get("source") != "wikimedia_commons"),
        "vehicles_with_real_photographs": sum(
            1 for v in vehicles_out
            if any(i.get("source") == "wikimedia_commons" for i in v.get("images") or [])),
        "catalog_vehicles_with_photographs": sum(
            1 for v in vehicles_out
            if v.get("catalog_vehicle")
            and any(i.get("source") == "wikimedia_commons" for i in v.get("images") or [])),
        "catalog_vehicles_with_glb": sum(1 for v in vehicles_out if v.get("catalog_vehicle") and v.get("glb")),
        "catalog_vehicles_with_both": sum(
            1 for v in vehicles_out
            if v.get("catalog_vehicle") and v.get("glb")
            and any(i.get("source") == "wikimedia_commons" for i in v.get("images") or [])),
        "catalog_vehicles_without_assets": sum(
            1 for v in vehicles_out if v.get("catalog_vehicle") and not v.get("images") and not v.get("glb")),
        "partial_models": len(ledger.get("partial_models") or []),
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


def _source_rows(sources: dict[str, Any]) -> list[list[Any]]:
    commons = sources.get("wikimedia_commons") or {}
    repo = sources.get("repository_complete_vehicles") or {}
    mint = sources.get("mint_free_3d_models") or {}
    github = sources.get("github_discovered_vehicles") or {}
    hf = sources.get("huggingface_datasets") or {}
    sketchfab = sources.get("sketchfab_discovered") or {}
    return [
        ["Wikimedia Commons (photographs)", f"{commons.get('searched', 0)} queries",
         commons.get("acquired", 0), commons.get("bytes", 0),
         f"licence rejected {commons.get('rejected_licence', 0)}, format rejected "
         f"{commons.get('rejected_format', 0)}, not a photograph {commons.get('rejected_irrelevant', 0)}, "
         f"duplicate {commons.get('rejected_duplicate', 0)}, failed {commons.get('failed', 0)}"],
        ["Repository complete vehicles (GLB)", f"{repo.get('considered', 0)} considered",
         repo.get("copied", 0), repo.get("bytes", 0),
         f"too large {repo.get('skipped_too_large', 0)}, rejected incomplete "
         f"{repo.get('rejected_incomplete_model', 0)}"],
        ["Mint free 3D models, GitHub Release (GLB)", f"{mint.get('considered', 0)} considered",
         mint.get("downloaded", 0), mint.get("bytes", 0),
         f"failed {mint.get('failed', 0)}, rejected incomplete "
         f"{mint.get('rejected_incomplete_model', 0)}"],
        ["GitHub repository search (GLB)", f"{github.get('search_queries', 0)} queries, "
         f"{github.get('repositories', 0)} repositories",
         github.get("downloaded", 0), github.get("bytes", 0),
         f"part rejected {github.get('rejected_part', 0)}, not a vehicle "
         f"{github.get('rejected_irrelevant', 0)}, licence rejected {github.get('rejected_licence', 0)}, "
         f"too large {github.get('skipped_too_large', 0)}, duplicate {github.get('skipped_duplicate', 0)}, "
         f"rejected incomplete {github.get('rejected_incomplete_model', 0)}, partial {github.get('partial_vehicles', 0)}, "
         f"cached {github.get('skipped_cached', 0)}, converted from glTF {github.get('converted_from_gltf', 0)}, "
         f"failed {github.get('failed', 0)}"],
        ["Hugging Face datasets (GLB)", f"{hf.get('search_queries', 0)} queries, {hf.get('datasets', 0)} datasets",
         hf.get("downloaded", 0), hf.get("bytes", 0),
         f"licence rejected {hf.get('rejected_licence', 0)}, gated {hf.get('skipped_gated', 0)}, part rejected "
         f"{hf.get('rejected_part', 0)}, not a vehicle {hf.get('rejected_irrelevant', 0)}, duplicate "
         f"{hf.get('skipped_duplicate', 0)}, rejected incomplete {hf.get('rejected_incomplete_model', 0)}, "
         f"partial {hf.get('partial_vehicles', 0)}, converted from glTF {hf.get('converted_from_gltf', 0)}, "
         f"failed {hf.get('failed', 0)}"],
        ["Sketchfab public API (records only)", f"{sketchfab.get('search_queries', 0)} queries, "
         f"{sketchfab.get('models_recorded', 0)} models recorded",
         sketchfab.get("downloaded", 0), sketchfab.get("bytes", 0),
         f"licence-compatible downloadable {sketchfab.get('compatible_licence_models', 0)}, not downloaded "
         f"{sketchfab.get('not_downloaded', 0)}, rejected incomplete "
         f"{sketchfab.get('rejected_incomplete_model', 0)}, failed {sketchfab.get('failed', 0)}"],
    ]


def _run_rows(runs: list[dict[str, Any]]) -> list[list[Any]]:
    return [[r.get("run_id"), r.get("date"), r.get("images"), r.get("repository_glbs"),
             r.get("release_glbs"), r.get("github_glbs", 0), r.get("huggingface_glbs", 0),
             r.get("sketchfab_glbs", 0), r.get("converted_from_gltf", 0), r.get("bytes")]
            for r in runs]


def write_reports(catalog: dict[str, Any], ledger: dict[str, Any], index_doc: dict[str, Any],
                  discovery: dict[str, Any] | None = None,
                  run: dict[str, Any] | None = None,
                  mapping: dict[str, Any] | None = None) -> None:
    counts = ledger["counts"]
    sources = ledger["sources"]
    lines = [
        "# Vehicle acquisition engine report (Phase 5.7, generated)",
        "",
        "Generated by `07_TOOLS_AND_CONVERSION/Collection/collect_vehicles.py` from",
        "`data/collection/index.json`, `data/collection/ledger.json`,",
        "`data/collection/mapping.json` and `data/collection/discovery.json`.",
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
        ["Rejections resolved by re-classification", counts.get("resolved_rejections", 0)],
        ["Image bytes", f"{counts['image_bytes']:,}"],
        ["GLB bytes", f"{counts['glb_bytes']:,}"],
        ["Real photographs (Wikimedia Commons)", counts.get("real_photographs", 0)],
        ["Model preview images", counts.get("preview_images", 0)],
        ["Vehicles with real photographs", counts.get("vehicles_with_real_photographs", 0)],
        ["Catalog vehicles with photographs", counts.get("catalog_vehicles_with_photographs", 0)],
        ["Catalog vehicles with a complete GLB", counts.get("catalog_vehicles_with_glb", 0)],
        ["Generic vehicle GLBs (not catalog matches)",
         max(0, int(counts.get("glb_models", 0)) - int(counts.get("catalog_vehicles_with_glb", 0)))],
        ["Catalog vehicles with both", counts.get("catalog_vehicles_with_both", 0)],
        ["Catalog vehicles with neither", counts.get("catalog_vehicles_without_assets", 0)],
        ["Partial vehicle models (outside the collection)", counts.get("partial_models", 0)],
    ])
    lines += ["", "## Source by source", ""]
    lines += md_table(["Source", "What was tried", "Acquired", "Bytes", "Notes"], _source_rows(sources))
    lines += ["", "## Discovery cache", ""]
    if isinstance(discovery, dict):
        github_cache = discovery.get("github_repositories") or {}
        hf_cache = discovery.get("huggingface_datasets") or {}
        sf_cache = discovery.get("sketchfab_models") or {}
        lines += md_table(["Cache", "Entries"], [
            ["GitHub repositories", len(github_cache)],
            ["Hugging Face datasets", len(hf_cache)],
            ["Sketchfab models", len(sf_cache)],
        ])
        lines += ["", "### GitHub repositories searched", ""]
        if github_cache:
            lines += md_table(["Repository", "Licence", "Status", "Vehicle candidates", "Downloaded", "Checked"],
                              [[name, entry.get("licence") or entry.get("licence_spdx"),
                                entry.get("status"), entry.get("vehicle_candidates", 0),
                                entry.get("downloaded", 0), entry.get("checked")]
                               for name, entry in sorted(github_cache.items())[:80]])
        else:
            lines += ["No GitHub repository has been searched yet."]
        lines += ["", "### Hugging Face datasets searched", ""]
        if hf_cache:
            lines += md_table(["Dataset", "Licence tag", "Licence", "Status", "Vehicle candidates", "Checked"],
                              [[name, entry.get("licence_tag"), entry.get("licence"), entry.get("status"),
                                entry.get("vehicle_candidates", 0), entry.get("checked")]
                               for name, entry in sorted(hf_cache.items())[:80]])
        else:
            lines += ["No Hugging Face dataset has been searched yet."]
        lines += ["", "### Sketchfab models recorded", ""]
        if sf_cache:
            lines += md_table(["UID", "Name", "Licence label", "Mapped licence", "GLB bytes", "Status"],
                              [[uid, entry.get("name"), entry.get("licence_label"), entry.get("licence"),
                                entry.get("glb_bytes"), entry.get("status")]
                               for uid, entry in list(sf_cache.items())[:80]])
        else:
            lines += ["No Sketchfab model has been recorded yet."]
    else:
        lines += ["No discovery cache is available."]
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
        lines += md_table(["Run", "Date", "Images", "Repository GLBs", "Release GLBs", "GitHub GLBs",
                           "Hugging Face GLBs", "Sketchfab GLBs", "Converted from glTF", "Bytes"],
                          _run_rows(ledger["runs"]))
    else:
        lines += ["No collection run has been recorded yet."]
    if isinstance(run, dict):
        lines += ["", "## This run", ""]
        lines += md_table(["Item", "Value"], [
            ["Run", run.get("run_id")], ["Date", run.get("date")], ["Images", run.get("images")],
            ["Repository GLBs", run.get("repository_glbs")], ["Release GLBs", run.get("release_glbs")],
            ["GitHub discovered GLBs", run.get("github_glbs", 0)],
            ["Hugging Face GLBs", run.get("huggingface_glbs", 0)],
            ["Sketchfab GLBs", run.get("sketchfab_glbs", 0)],
            ["Partial GLBs", run.get("partial_glbs", 0)],
            ["Recovered GLBs (re-classified rejections)", run.get("recovered_glbs", 0)],
            ["Converted from glTF", run.get("converted_from_gltf", 0)], ["Bytes", run.get("bytes")],
        ])
    lines += ["", "## Partial vehicle models", ""]
    partial_models = ledger.get("partial_models") or []
    if partial_models:
        lines += md_table(["Partial id", "Triangles", "Licence", "Source", "SHA-256"], [
            [p.get("partial_id"), p.get("triangles"), p.get("licence"), p.get("source"), p.get("sha256")]
            for p in partial_models[:80]])
    else:
        lines += ["No partial vehicle model is stored."]
    lines += ["", "## Asset mapping", ""]
    if isinstance(mapping, dict):
        mc = mapping.get("counts") or {}
        lines += md_table(["Mapping measure", "Value"], [
            ["Complete GLBs mapped", mc.get("glb_records", 0)],
            ["GLBs mapped to a catalog vehicle", mc.get("catalog_glb_records", 0)],
            ["Production vehicle GLBs (catalog matches)", mc.get("production_vehicle_glbs", 0)],
            ["Generic vehicle GLBs (not catalog matches)", mc.get("generic_vehicle_glbs", 0)],
            ["Complete GLBs with no catalog entry", mc.get("unmatched_catalog_glbs", 0)],
            ["Catalog vehicles", mc.get("catalog_vehicles", 0)],
            ["Catalog vehicles with a complete GLB", mc.get("catalog_vehicles_with_glb", 0)],
            ["Catalog vehicles without a complete GLB", mc.get("catalog_vehicles_without_glb", 0)],
            ["Partial (non-collection) models", mc.get("partial_models", 0)],
            ["Possible duplicate models", mc.get("possible_duplicate_models", 0)],
        ])
        matches = mapping.get("catalog_matches") or []
        if matches:
            lines += ["", "### Production vehicle GLB matches (catalog)", ""]
            for entry in matches:
                match = entry.get("match") or {}
                glb = entry.get("glb") or {}
                lines += [f"- **{entry.get('brand')} {entry.get('model')} {entry.get('generation')}** "
                          f"(`{entry.get('vehicle_id')}`) — {glb.get('file')} · {glb.get('triangles')} triangles · "
                          f"{glb.get('licence')} · basis: {match.get('basis')}",
                          "  - evidence: " + " | ".join(str(item) for item in (match.get("evidence") or []))]
        unmatched = mapping.get("unmatched_catalog_glbs") or []
        if unmatched:
            lines += ["", "### Complete GLBs with no catalog entry", ""]
            lines += md_table(["Vehicle", "Brand", "Model", "Match basis", "Source"], [
                [e.get("vehicle_id"), e.get("brand"), e.get("model"), (e.get("match") or {}).get("basis"),
                 (e.get("glb") or {}).get("source")] for e in unmatched[:120]])
        duplicates = mapping.get("possible_duplicate_models") or []
        if duplicates:
            lines += ["", "### Possible duplicate models", ""]
            lines += md_table(["Model tokens", "Vehicles"], [
                [d.get("model_tokens"), ", ".join(d.get("vehicles") or [])] for d in duplicates[:40]])
    else:
        lines += ["No mapping audit is available."]
    lines += ["", "## Rejected candidates", ""]
    rejections = ledger.get("rejections") or []
    if rejections:
        lines += md_table(["Asset", "Vehicle", "Source", "Resolved as", "Reason"],
                          [[r.get("asset_id"), r.get("vehicle_id") or r.get("stored_as"), r.get("source"),
                            r.get("resolved") or "", r.get("reason")] for r in rejections[-120:]])
    else:
        lines += ["No candidate GLB was rejected."]
    lines += ["", "## Errors", ""]
    errors = ledger.get("errors") or []
    if errors:
        lines += md_table(["Stage", "Vehicle / asset", "Error"],
                          [[e.get("stage"), e.get("vehicle") or e.get("asset_id") or e.get("repository")
                            or e.get("dataset") or e.get("uid") or e.get("query"), e.get("error")]
                           for e in errors[-80:]])
    else:
        lines += ["No acquisition error was recorded."]
    text = "\n".join(lines)
    write_text(REPORTS / "COLLECTION_REPORT.md", text)
    write_text(ENGINE_REPORTS / "ACQUISITION_ENGINE_REPORT.md", text)
    write_text(P55_REPORTS / "ACQUISITION_ENGINE_REPORT.md", text)
    write_text(P57_REPORTS / "ACQUISITION_ENGINE_REPORT.md", text)


# --------------------------------------------------------------------------- cli
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Collect complete-vehicle photographs and GLB models.")
    parser.add_argument("--mode", choices=["images", "glbs", "release-glbs", "discover", "index", "all"],
                        default="all")
    parser.add_argument("--image-limit", type=int, default=DEFAULT_IMAGE_LIMIT)
    parser.add_argument("--image-bytes", type=int, default=DEFAULT_IMAGE_BYTES)
    parser.add_argument("--images-per-vehicle", type=int, default=DEFAULT_IMAGES_PER_VEHICLE)
    parser.add_argument("--repo-files", type=int, default=DEFAULT_REPO_FILES)
    parser.add_argument("--repo-bytes", type=int, default=DEFAULT_REPO_BYTES)
    parser.add_argument("--repo-max-file-bytes", type=int, default=DEFAULT_REPO_MAX_FILE)
    parser.add_argument("--release-limit", type=int, default=DEFAULT_RELEASE_LIMIT)
    parser.add_argument("--release-bytes", type=int, default=DEFAULT_RELEASE_BYTES)
    parser.add_argument("--discover-files", type=int, default=DEFAULT_DISCOVER_FILES)
    parser.add_argument("--discover-bytes", type=int, default=DEFAULT_DISCOVER_BYTES)
    parser.add_argument("--discover-max-file-bytes", type=int, default=DISCOVER_MAX_FILE)
    parser.add_argument("--run-id", default=os.environ.get("GITHUB_RUN_ID") or "manual")
    parser.add_argument("--date", default=os.environ.get("COLLECT_DATE")
                        or datetime.now(timezone.utc).date().isoformat())
    args = parser.parse_args(argv)

    catalog = load_json(CATALOG_PATH)
    if not isinstance(catalog, dict) or not catalog.get("vehicles"):
        print("FATAL: cannot read vehicle_catalog.json", file=sys.stderr)
        return 1
    ledger = load_ledger()
    discovery = load_discovery()
    run = {"run_id": args.run_id, "date": args.date, "images": 0, "repository_glbs": 0, "release_glbs": 0,
           "github_glbs": 0, "huggingface_glbs": 0, "sketchfab_glbs": 0, "partial_glbs": 0,
           "recovered_glbs": 0, "converted_from_gltf": 0, "bytes": 0}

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
    if args.mode in ("discover", "all"):
        converted_before = (ledger["sources"]["github_discovered_vehicles"].get("converted_from_gltf", 0)
                            + ledger["sources"]["huggingface_datasets"].get("converted_from_gltf", 0)
                            + ledger["sources"]["sketchfab_discovered"].get("converted_from_gltf", 0))
        github_glbs, github_bytes = acquire_github_discovered(
            catalog, ledger, discovery, limit=args.discover_files, max_bytes=args.discover_bytes,
            max_file_bytes=args.discover_max_file_bytes, run_id=args.run_id, date=args.date)
        run["github_glbs"] = github_glbs
        run["bytes"] += github_bytes
        hf_glbs, hf_bytes = acquire_huggingface_discovered(
            catalog, ledger, discovery, limit=args.discover_files, max_bytes=args.discover_bytes,
            max_file_bytes=args.discover_max_file_bytes, run_id=args.run_id, date=args.date)
        run["huggingface_glbs"] = hf_glbs
        run["bytes"] += hf_bytes
        sketchfab_glbs, sketchfab_bytes = discover_sketchfab(
            catalog, ledger, discovery, run_id=args.run_id, date=args.date)
        run["sketchfab_glbs"] = sketchfab_glbs
        run["bytes"] += sketchfab_bytes
        converted_after = (ledger["sources"]["github_discovered_vehicles"].get("converted_from_gltf", 0)
                           + ledger["sources"]["huggingface_datasets"].get("converted_from_gltf", 0)
                           + ledger["sources"]["sketchfab_discovered"].get("converted_from_gltf", 0))
        run["converted_from_gltf"] += max(0, converted_after - converted_before)
        partial_glbs, recovered_glbs, partial_bytes = acquire_partial_from_rejections(
            catalog, ledger, discovery, limit=24, max_bytes=20 * 1024 * 1024,
            max_file_bytes=DISCOVER_MAX_FILE, run_id=args.run_id, date=args.date)
        run["partial_glbs"] = partial_glbs
        run["recovered_glbs"] = recovered_glbs
        run["bytes"] += partial_bytes

    index_doc = build_index(catalog, ledger)
    mapping = build_mapping(catalog, ledger)
    if any(run[k] for k in ("images", "repository_glbs", "release_glbs", "github_glbs", "huggingface_glbs",
                            "sketchfab_glbs", "partial_glbs", "recovered_glbs")):
        ledger["runs"].append(run)
    write_json(LEDGER_PATH, ledger)
    write_json(DISCOVERY_PATH, discovery)
    write_reports(catalog, ledger, index_doc, discovery=discovery, run=run, mapping=mapping)
    counts = index_doc["counts"]
    print(f"collection: {counts['vehicles']} vehicles, {counts['images']} photographs, "
          f"{counts['glb_models']} complete GLBs ({counts.get('catalog_vehicles_with_glb', 0)} production catalog "
          f"matches), {counts.get('partial_models', 0)} partial, "
          f"{counts['rejected_incomplete_models']} rejected; "
          f"run added images {run['images']}, repo GLBs {run['repository_glbs']}, release GLBs "
          f"{run['release_glbs']}, GitHub GLBs {run['github_glbs']}, Hugging Face GLBs {run['huggingface_glbs']}, "
          f"Sketchfab GLBs {run['sketchfab_glbs']}, partial {run['partial_glbs']}, bytes {run['bytes']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
