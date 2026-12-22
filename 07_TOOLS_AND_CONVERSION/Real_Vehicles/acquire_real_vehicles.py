#!/usr/bin/env python3
"""Milestone 2: acquire, convert/validate and publish real vehicle GLB models.

The pipeline reads the public ``cadusr/obd-car-models`` catalogue of real-brand
car GLBs, downloads each model whose own licence allows redistribution (CC BY,
CC BY-SA, CC0, CC BY-NC or CC BY-NC-SA), verifies the upstream SHA-256, parses the GLB container,
classifies it as complete / partial / rejected, downloads the model's real
Sketchfab preview image, organises it into ``REAL_VEHICLE_ASSETS`` and writes
machine-readable manifests, a viewer/garage index and reports.

Storage:
  * every valid GLB is uploaded to the GitHub Release ``--release-tag`` and its
    asset_url is recorded in the manifest (no repository size explosion);
  * a selected subset is also committed under REAL_VEHICLE_ASSETS/ within the
    inline byte budget, so the repository contains real GLB files directly;
  * a rerun reuses every valid record already in the manifest and does not
    download the same file again.

Standard library only. No placeholder GLB is ever created. No model is marked
X-Ray Ready in this milestone.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "07_TOOLS_AND_CONVERSION" / "Real_Vehicles"
REAL = ROOT / "REAL_VEHICLE_ASSETS"
MANIFESTS = REAL / "MANIFESTS"
REPORTS = REAL / "REPORTS"
THUMBS = REAL / "THUMBNAILS"
GARAGE_DETAILS = MANIFESTS / "garage"
VEHICLE_DETAILS = MANIFESTS / "vehicles"

GLB_DIR = ROOT / "07_TOOLS_AND_CONVERSION" / "GLB_Optimization"
if str(GLB_DIR) not in sys.path:
    sys.path.insert(0, str(GLB_DIR))
from glb_parser import parse_glb_bytes  # noqa: E402

UPSTREAM_REPO = "cadusr/obd-car-models"
UPSTREAM_BRANCH = "main"
UPSTREAM_CATALOG = f"https://raw.githubusercontent.com/{UPSTREAM_REPO}/{UPSTREAM_BRANCH}/catalog.json"
UPSTREAM_RAW_BASE = f"https://raw.githubusercontent.com/{UPSTREAM_REPO}/{UPSTREAM_BRANCH}/"
UPSTREAM_REPO_URL = f"https://github.com/{UPSTREAM_REPO}"
SKETCHFAB_API = "https://api.sketchfab.com/v3/models/"
OWN_REPO = "elikhademi68-sketch/Global-Automotive-3D-Assets"
RELEASE_TAG_DEFAULT = "real-vehicle-glb-v1"
RELEASE_URL_BASE = f"https://github.com/{OWN_REPO}/releases/download/"
USER_AGENT = "Global-Automotive-3D-Assets-real-acquisition/1.0"

DEFAULT_INLINE_BUDGET = 45 * 1024 * 1024
DEFAULT_INLINE_MAX_FILE = 6 * 1024 * 1024
DEFAULT_MAX_FILE = 40 * 1024 * 1024
MIN_TRIANGLES = 1000
MAX_THUMB_BYTES = 3 * 1024 * 1024
EVIDENCE_DATE = datetime.now(timezone.utc).strftime("%Y-%m-%d")

ALLOWED_LICENSES = {
    "CC-BY-4.0": {
        "name": "CC BY 4.0", "commercial_use_allowed": True,
        "redistribution_allowed": True, "attribution_required": True,
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
    },
    "CC-BY-SA-4.0": {
        "name": "CC BY-SA 4.0", "commercial_use_allowed": True,
        "redistribution_allowed": True, "attribution_required": True,
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
    },
    "CC0-1.0": {
        "name": "CC0 1.0", "commercial_use_allowed": True,
        "redistribution_allowed": True, "attribution_required": False,
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
    },
    "CC-BY-NC-4.0": {
        "name": "CC BY-NC 4.0", "commercial_use_allowed": False,
        "redistribution_allowed": True, "attribution_required": True,
        "license_url": "https://creativecommons.org/licenses/by-nc/4.0/",
    },
    "CC-BY-NC-SA-4.0": {
        "name": "CC BY-NC-SA 4.0", "commercial_use_allowed": False,
        "redistribution_allowed": True, "attribution_required": True,
        "license_url": "https://creativecommons.org/licenses/by-nc-sa/4.0/",
    },
}

COMPONENT_GROUPS = {
    "body": ("body", "chassis", "shell", "exterior", "bumper", "hood", "door"),
    "cabin_dashboard": ("cabin", "interior", "dashboard", "seat", "steering"),
    "engine": ("engine", "motor", "cylinder"),
    "gearbox": ("gearbox", "transmission", "gear"),
    "chassis": ("chassis", "frame", "axle"),
    "suspension": ("suspension", "shock", "strut", "spring"),
    "brakes": ("brake", "caliper", "disc"),
    "wheels": ("wheel", "tire", "tyre", "rim"),
    "radiator_cooling": ("radiator", "cooling", "cooler"),
    "exhaust": ("exhaust", "muffler", "silencer"),
    "battery_electrical": ("battery", "electrical", "wiring"),
    "interior_parts_separable": ("interior", "seat", "dashboard", "steering", "cabin"),
}

IRAN_IMPORTED_MAKES = {"peugeot", "renault"}
IRAN_LOCAL_MAKES = {
    "iran khodro": "IRAN_KHODRO", "ikco": "IRAN_KHODRO", "saipa": "SAIPA",
    "bahman": "BAHMAN", "kerman motor": "KERMAN_MOTOR", "modiran khodro": "MODIRAN_KHODRO",
}
ELECTRIC_MAKES = {"tesla", "byd", "polestar", "nio", "xpeng", "rivian", "lucid", "zeekr"}
ELECTRIC_MODEL_TOKENS = {
    "model 3", "model s", "model x", "model y", "i3", "i8", "leaf", "ev6", "niro",
    "taycan", "ora 03", "ora good cat", "dolphin", "seal", "han", "atto", "song",
    "volt", "bolt", "e tron", "id 3", "id 4", "kona electric", "xc40 recharge",
    "500e", "e partner",
}
CLASSIC_TOKENS = {
    "e30", "147", "fusca", "kombi", "chevette", "corcel", "monza", "kadett",
    "escort xr3", "marea weekend", "uno mille",
}
SPORTS_MAKES = {
    "ferrari", "lamborghini", "mclaren", "porsche", "aston martin", "maserati",
    "lotus", "bugatti", "koenigsegg", "rimac",
}
SPORTS_MODEL_TOKENS = {
    "911", "718", "cayman", "boxster", "gt", "gt3", "gt4", "amg gt", "r8", "rs6",
    "tt", "m3", "m4", "m5", "m8", "stinger", "gtr", "gt r", "corvette", "camaro",
    "mustang", "supra", "nsx", "tycan", "taycan", "720s", "huracan", "aventador",
    "f8", "488", "roma", "db11", "db9", "dbs", "vantage", "lc500", "r8",
}
SUV_TOKENS = {"cayenne", "macan", "urus", "bentayga", "dbx", "cullinan"}
HEAVY_MODEL_TOKENS = {
    "sprinter", "master", "transit", "daily", "ducato", "boxer", "cargo", "truck",
    "bus", "lorry", "semi", "heavy", "canavieiro", "bombeiros",
}
COMMERCIAL_MODEL_TOKENS = {
    "sprinter", "master", "transit", "courier", "doblo", "partner", "carnival",
    "montana", "s10", "strada", "toro", "saveiro", "ranger", "frontier", "l200",
    "pajero", "hilux", "amarok", "aranok", "pickup", "van", "minivan",
}
MAKE_COUNTRY_FALLBACK = {
    "aston martin": "United Kingdom", "audi": "Germany", "bentley": "United Kingdom",
    "bmw": "Germany", "byd": "China", "chevrolet": "United States",
    "citroen": "France", "fiat": "Italy", "ford": "United States", "gwm": "China",
    "honda": "Japan", "hyundai": "South Korea", "jeep": "United States",
    "kia": "South Korea", "land rover": "United Kingdom", "mercedes benz": "Germany",
    "mitsubishi": "Japan", "nissan": "Japan", "peugeot": "France",
    "porsche": "Germany", "renault": "France", "volkswagen": "Germany",
    "volvo": "Sweden", "toyota": "Japan", "mazda": "Japan", "subaru": "Japan",
    "ferrari": "Italy", "lamborghini": "Italy", "mclaren": "United Kingdom",
    "lexus": "Japan", "tesla": "United States", "dodge": "United States",
    "alfa romeo": "Italy", "skoda": "Czechia", "seat": "Spain", "cupra": "Spain",
}
GEN_RE = re.compile(
    r"\b(?:E(?:12|21|30|36|39|46|53|60|63|65|70|83|84|85|87|88|90|91|92)|"
    r"F(?:10|20|30|32|80|82|87|90)|G(?:20|22|29|30|80|82|87)|"
    r"W(?:201|202|203|204|205|206|210|211|212|213|221|222|223)|"
    r"MK[1-8]|C[3-8])\b",
    re.IGNORECASE,
)


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ascii_text(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    return text.encode("ascii", "ignore").decode("ascii")


def norm_text(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", " ", ascii_text(value).lower()).strip()


def has_token(text: str, token: str) -> bool:
    """Whole-token/phrase match, so 'i3' never matches 'i30' and 'ev' never matches 'evoque'."""
    token = norm_text(token)
    if not token:
        return False
    return re.search(r"(?<![a-z0-9])" + re.escape(token) + r"(?![a-z0-9])", text) is not None


def slug(value: object) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", ascii_text(value).upper()).strip("_")


def lower_slug(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "-", ascii_text(value).lower()).strip("-")


def load_json(path: Path) -> Any:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - a corrupt manifest is replaced by a fresh run
        return None


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def request_bytes(url: str, max_bytes: int, timeout: int = 60, retries: int = 3) -> tuple[bytes | None, str | None]:
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json, image/*, */*"}
    last_error = "request failed"
    for attempt in range(retries + 1):
        try:
            request = urllib.request.Request(url, headers=headers, method="GET")
            with urllib.request.urlopen(request, timeout=timeout) as response:
                data = response.read(max_bytes + 1)
                if len(data) > max_bytes:
                    return None, f"response is larger than {max_bytes} bytes"
                return data, None
        except urllib.error.HTTPError as exc:
            last_error = f"HTTP {exc.code} for {url}"
            if exc.code in (400, 401, 403, 404, 410):
                return None, last_error
        except Exception as exc:  # noqa: BLE001 - retry network failures
            last_error = f"{type(exc).__name__}: {exc}"
        if attempt < retries:
            time.sleep(min(2 ** attempt, 8))
    return None, last_error


def request_json(url: str, max_bytes: int = 3_000_000, timeout: int = 40) -> tuple[dict | None, str | None]:
    data, error = request_bytes(url, max_bytes=max_bytes, timeout=timeout, retries=3)
    if error is not None or data is None:
        return None, error or "empty response"
    try:
        parsed = json.loads(data.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        return None, f"invalid JSON: {exc}"
    if not isinstance(parsed, dict):
        return None, "JSON root is not an object"
    return parsed, None


def license_info(label: object, url: object = None, slug_value: object = None) -> dict[str, Any]:
    """Return normalised licence facts. Unknown stays null; never guessed true."""
    key = norm_text(label)
    slug_key = norm_text(slug_value)
    link = str(url or "").strip().lower().replace("http://", "https://")
    licence_id = None
    if key in {"cc attribution", "creative commons attribution", "cc by 4 0", "cc by", "cc-by-4.0"}:
        licence_id = "CC-BY-4.0"
    elif key in {"cc attribution sharealike", "cc attribution share alike", "creative commons attribution sharealike",
                 "cc by sa 4 0", "cc by-sa 4.0"}:
        licence_id = "CC-BY-SA-4.0"
    elif key in {"cc0", "cc0 1 0", "cc zero", "public domain", "creative commons zero"}:
        licence_id = "CC0-1.0"
    elif key in {"cc attribution noncommercial", "creative commons attribution noncommercial",
                 "cc by nc 4 0", "cc-by-nc-4.0"}:
        licence_id = "CC-BY-NC-4.0"
    elif key in {"cc attribution noncommercial sharealike", "cc attribution noncommercial share alike",
                 "creative commons attribution noncommercial sharealike", "cc by nc sa 4 0",
                 "cc-by-nc-sa-4.0"}:
        licence_id = "CC-BY-NC-SA-4.0"
    if slug_key in {"by", "cc-by-4.0"}:
        licence_id = "CC-BY-4.0"
    elif slug_key in {"by-sa", "cc-by-sa-4.0"}:
        licence_id = "CC-BY-SA-4.0"
    elif slug_key in {"cc0", "zero"}:
        licence_id = "CC0-1.0"
    elif slug_key in {"by-nc"}:
        licence_id = "CC-BY-NC-4.0"
    elif slug_key in {"by-nc-sa"}:
        licence_id = "CC-BY-NC-SA-4.0"
    if licence_id is None and link:
        if "by-nc-sa" in link:
            licence_id = "CC-BY-NC-SA-4.0"
        elif "by-nc" in link:
            licence_id = "CC-BY-NC-4.0"
        elif "by-sa" in link:
            licence_id = "CC-BY-SA-4.0"
        elif "/by/" in link or link.endswith("/by/4.0/"):
            licence_id = "CC-BY-4.0"
        elif "zero" in link or "publicdomain/zero" in link:
            licence_id = "CC0-1.0"
    info = ALLOWED_LICENSES.get(licence_id or "")
    if info:
        return {"license": licence_id, "license_id": licence_id,
                "license_url": info["license_url"],
                "commercial_use_allowed": info["commercial_use_allowed"],
                "redistribution_allowed": info["redistribution_allowed"],
                "attribution_required": info["attribution_required"],
                "in_allowed_set": True}
    if licence_id and licence_id.startswith("CC-BY-NC"):
        return {"license": licence_id, "license_id": licence_id, "license_url": link or None,
                "commercial_use_allowed": False, "redistribution_allowed": True,
                "attribution_required": True, "in_allowed_set": False}
    return {"license": str(label).strip() if label else None, "license_id": None,
            "license_url": link or None, "commercial_use_allowed": None,
            "redistribution_allowed": None, "attribution_required": None,
            "in_allowed_set": False}


def extract_year(name: str, credit: str, api: dict | None) -> tuple[int | None, str, str | None]:
    texts = [("credit", credit), ("name", name)]
    if api:
        texts.extend([("sketchfab_name", api.get("name")), ("sketchfab_description", api.get("description"))])
    for label, text_value in texts:
        text = str(text_value or "")
        if not text:
            continue
        year_range = re.search(r"\b(19[5-9]\d|20[0-2]\d)\s*[-–/]\s*((?:19|20)\d{2})\b", text)
        if year_range:
            start = int(year_range.group(1))
            end = int(year_range.group(2))
            if 1950 <= start <= 2026 and start <= end <= 2026:
                return start, f"{label}_start_year", f"{start}-{end}"
        years = [int(y) for y in re.findall(r"\b(19[5-9]\d|20[0-2]\d)\b", text)]
        years = [y for y in years if 1950 <= y <= 2026]
        if years:
            return min(years), label, None
    return None, "not_stated", None


def extract_generation(*texts: object) -> str | None:
    for value in texts:
        if not value:
            continue
        if isinstance(value, list):
            value = " ".join(str(x) for x in value)
        match = GEN_RE.search(ascii_text(value))
        if match:
            return match.group(0).upper().replace("-", "")
    return None


def strip_make_prefix(name: str, make: str) -> str:
    tokens = norm_text(name).split()
    make_tokens = norm_text(make).split()
    if tokens and make_tokens and tokens[:len(make_tokens)] == make_tokens:
        rest = tokens[len(make_tokens):]
        if rest:
            return " ".join(rest)
    text = ascii_text(name).strip()
    if make and norm_text(text).startswith(norm_text(make) + " "):
        text = text[len(ascii_text(make).strip()):].strip(" -_")
    return text or ascii_text(name).strip() or "UNKNOWN"


def make_country(make: str) -> tuple[str | None, str]:
    key = norm_text(make)
    index = load_json(ROOT / "data" / "manufacturers" / "index.json") or {}
    for item in (index.get("manufacturers") or []) if isinstance(index, dict) else []:
        if norm_text(item.get("name")) == key or norm_text(item.get("id")) == key:
            country = item.get("country")
            if country:
                return str(country), "data/manufacturers/index.json"
    for name_key, country in MAKE_COUNTRY_FALLBACK.items():
        if key == name_key or key == name_key.replace(" benz", "-benz"):
            return country, "curated_make_country_map"
    return None, "not_stated"


def classify_category(make: str, model: str, body_type: int | None,
                      year: int | None, generation: str | None) -> tuple[str, str]:
    """Return (category_folder, vehicle_category)."""
    make_key = norm_text(make)
    model_key = norm_text(model)
    tokens = set(model_key.split())
    text = f"{make_key} {model_key} {norm_text(generation)}"
    if make_key in IRAN_LOCAL_MAKES:
        return f"IRAN_MARKET/{IRAN_LOCAL_MAKES[make_key]}", "Iran-market vehicle"
    if make_key in IRAN_IMPORTED_MAKES:
        return "IRAN_MARKET/IMPORTED", "Iran-market imported vehicle"
    if make_key in ELECTRIC_MAKES or any(has_token(model_key, tok) for tok in ELECTRIC_MODEL_TOKENS):
        return "ELECTRIC_HYBRID", "Electric / Hybrid"
    if (year is not None and year <= 1995) or any(has_token(model_key, tok) for tok in CLASSIC_TOKENS) \
            or (generation and generation.upper() in {"E30", "MK1"} and year is not None and year <= 1995):
        return "CLASSIC_CARS", "Classic car"
    is_heavy = any(has_token(model_key, tok) for tok in HEAVY_MODEL_TOKENS)
    if is_heavy:
        return "HEAVY_VEHICLES", "Heavy vehicle"
    is_van = any(has_token(model_key, tok) for tok in {"van", "minivan", "sprinter", "master", "transit", "courier", "doblo", "partner", "carnival"})
    if body_type == 3 or is_van:
        return "COMMERCIAL_VEHICLES", "Commercial vehicle"
    is_suv_token = any(has_token(model_key, tok) for tok in SUV_TOKENS)
    if body_type == 2 and not (make_key in SPORTS_MAKES and not is_suv_token):
        return "SUV_OFFROAD", "SUV / Off-road"
    if make_key in SPORTS_MAKES or any(has_token(model_key, tok) for tok in SPORTS_MODEL_TOKENS):
        return "SPORTS_CARS", "Sports car"
    if body_type == 0:
        return "PASSENGER_CARS", "Hatchback"
    if body_type == 1:
        return "PASSENGER_CARS", "Sedan / Coupe"
    if body_type == 2:
        return "SUV_OFFROAD", "SUV / Off-road"
    return "PASSENGER_CARS", "Passenger car"


def detect_parts(mesh_names: list[str]) -> list[str]:
    joined = " ".join(norm_text(x) for x in mesh_names)
    found = []
    for group, tokens in COMPONENT_GROUPS.items():
        if any(token in joined for token in tokens):
            found.append(group)
    return found


def bbox_metrics(bounds_min: list[float] | None, bounds_max: list[float] | None) -> dict[str, Any]:
    if not (isinstance(bounds_min, list) and isinstance(bounds_max, list)
            and len(bounds_min) >= 3 and len(bounds_max) >= 3):
        return {"dimensions_m": None, "max_dimension": None, "unit_guess": "unknown",
                "plausible_car_size": False, "bounds_min": bounds_min, "bounds_max": bounds_max}
    dims = [round(abs(float(bounds_max[i]) - float(bounds_min[i])), 4) for i in range(3)]
    max_dim = max(dims)
    unit_guess = "unknown"
    plausible = False
    if 1.0 <= max_dim <= 10.0:
        unit_guess = "meters"
        plausible = 1.2 <= max_dim <= 8.0
    elif 1000.0 <= max_dim <= 10000.0:
        unit_guess = "millimeters"
        plausible = 1200.0 <= max_dim <= 8000.0
    return {"dimensions_m": dims, "max_dimension": max_dim, "unit_guess": unit_guess,
            "plausible_car_size": plausible, "bounds_min": bounds_min, "bounds_max": bounds_max}


def choose_thumbnail(api: dict | None) -> dict | None:
    if not isinstance(api, dict):
        return None
    images = ((api.get("thumbnails") or {}).get("images") or []) if isinstance(api.get("thumbnails"), dict) else []
    usable = []
    for item in images:
        if not isinstance(item, dict):
            continue
        url = item.get("url")
        width = item.get("width")
        if isinstance(url, str) and url.startswith("https://") and isinstance(width, int) and width > 0:
            usable.append(item)
    if not usable:
        return None
    usable.sort(key=lambda i: (0 if 720 <= int(i.get("width", 0)) <= 1024 else 1,
                               abs(int(i.get("width", 0)) - 720)))
    return usable[0]


def image_extension(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def fetch_sketchfab(source_url: str) -> dict[str, Any]:
    uid = ""
    if source_url:
        parsed = urllib.parse.urlparse(source_url)
        path = parsed.path.rstrip("/")
        # Sketchfab URLs end in <slug>-<32-hex-uid>; the uid is not the whole slug.
        matches = re.findall(r"[0-9a-fA-F]{32}", path)
        if matches:
            uid = matches[-1]
        else:
            tail = path.split("/")[-1]
            if re.fullmatch(r"[0-9a-fA-F]{16,40}", tail):
                uid = tail
    if not uid:
        return {"api_checked": False, "api_error": "no Sketchfab model uid in source URL", "data": None}
    data, error = request_json(SKETCHFAB_API + uid)
    if error is not None or data is None:
        return {"api_checked": False, "api_error": error or "no response", "data": None}
    return {"api_checked": True, "api_error": None, "data": data}



def existing_record_usable(record: dict[str, Any]) -> bool:
    if not isinstance(record, dict):
        return False
    if record.get("classification") not in {"A_complete", "B_partial"}:
        return False
    sha = str(record.get("sha256") or "")
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        return False
    storage = record.get("storage")
    if storage == "repository":
        local = record.get("local_path")
        if not isinstance(local, str) or not local:
            return False
        path = ROOT / local
        if not path.is_file():
            return False
        try:
            return sha256_file(path) == sha
        except OSError:
            return False
    if storage == "github_release":
        asset_url = str(record.get("asset_url") or "")
        return asset_url.startswith(RELEASE_URL_BASE)
    return False


def download_candidate_file(candidate: dict[str, Any], staging: Path,
                            max_file: int) -> tuple[bytes | None, str | None, str]:
    rel = str(candidate.get("file") or "").strip().lstrip("/")
    if not rel:
        return None, "catalogue entry has no file path", ""
    if not rel.lower().endswith((".glb", ".gltf")):
        return None, f"unsupported format (only GLB/glTF conversion is automated): {rel}", rel
    url = UPSTREAM_RAW_BASE + urllib.parse.quote(rel, safe="/")
    data, error = request_bytes(url, max_bytes=max_file, timeout=90, retries=4)
    if error is not None or data is None:
        return None, error or "download failed", url
    if not data:
        return None, "empty file", url
    if rel.lower().endswith(".glb"):
        return data, None, url
    # A .gltf bundle can be packed into GLB with the repository's existing packer.
    try:
        acq_dir = str(ROOT / "07_TOOLS_AND_CONVERSION" / "Acquisition")
        if acq_dir not in sys.path:
            sys.path.insert(0, acq_dir)
        from gltf_to_glb import pack_gltf
    except Exception as exc:  # noqa: BLE001
        return None, f"glTF packer unavailable: {exc}", url
    base = rel.rsplit("/", 1)[0] + "/" if "/" in rel else ""

    def resolve(uri: str) -> tuple[bytes, str | None]:
        if uri.startswith("data:"):
            from gltf_to_glb import _read_uri  # type: ignore[attr-defined]
            return _read_uri(uri, lambda _u: (b"", None))
        target = UPSTREAM_RAW_BASE + urllib.parse.quote(base + uri, safe="/")
        child, child_error = request_bytes(target, max_bytes=max_file, timeout=90, retries=3)
        if child_error or child is None:
            raise ValueError(child_error or f"could not fetch {uri}")
        return child, None

    try:
        packed = pack_gltf(data, resolve, max_bytes=max_file)
    except Exception as exc:  # noqa: BLE001
        return None, f"glTF to GLB conversion failed: {exc}", url
    return packed, None, url


def process_candidate(candidate: dict[str, Any], staging: Path, max_file: int) -> dict[str, Any]:
    cid = str(candidate.get("id") or "").strip()
    name = str(candidate.get("name") or "").strip()
    make = str(candidate.get("make") or "").strip()
    model = strip_make_prefix(name, make) if name and make else ""
    source_url = str(candidate.get("source") or "").strip()
    credit = str(candidate.get("credit") or "").strip()
    original_file = str(candidate.get("file") or "").strip()
    if not (cid and name and make and source_url):
        return {"ok": False, "rejection": {
            "source_candidate_id": cid or None, "name": name or None, "brand": make or None,
            "reason": "incomplete catalogue entry (id, name, make or source missing)",
            "download_status": "not_attempted", "validation_status": "rejected",
        }}
    info = license_info(candidate.get("license"), candidate.get("licenseUrl"))
    if not info["in_allowed_set"]:
        return {"ok": False, "rejection": {
            "source_candidate_id": cid, "name": name, "brand": make, "model": model,
            "source_url": source_url, "original_file": original_file,
            "license": info["license"], "license_id": info["license_id"],
            "license_url": info["license_url"],
            "commercial_use_allowed": info["commercial_use_allowed"],
            "redistribution_allowed": info["redistribution_allowed"],
            "reason": ("licence is unknown or outside the selected redistributable CC set"
                       if info["license_id"] else "licence unknown, not assumed permitted"),
            "download_status": "not_downloaded_licence_not_selected",
            "validation_status": "rejected",
        }}
    expected_sha = str(candidate.get("sha256") or "").strip().lower()
    expected_size = candidate.get("sizeBytes")
    if not re.fullmatch(r"[0-9a-f]{64}", expected_sha):
        return {"ok": False, "rejection": {
            "source_candidate_id": cid, "name": name, "brand": make, "model": model,
            "source_url": source_url, "original_file": original_file,
            "license": info["license"], "license_id": info["license_id"],
            "reason": "upstream catalogue has no valid SHA-256", "download_status": "not_downloaded",
            "validation_status": "rejected",
        }}
    if not source_url.startswith("https://"):
        return {"ok": False, "rejection": {
            "source_candidate_id": cid, "name": name, "brand": make, "model": model,
            "source_url": source_url, "original_file": original_file,
            "license": info["license"], "license_id": info["license_id"],
            "reason": "source URL is not https", "download_status": "not_downloaded",
            "validation_status": "rejected",
        }}
    data, error, raw_url = download_candidate_file(candidate, staging, max_file)
    if error is not None or data is None:
        return {"ok": False, "rejection": {
            "source_candidate_id": cid, "name": name, "brand": make, "model": model,
            "source_url": source_url, "original_file": original_file,
            "download_url": raw_url, "license": info["license"], "license_id": info["license_id"],
            "reason": error or "download failed", "download_status": "download_failed",
            "validation_status": "rejected",
        }}
    actual_sha = sha256_bytes(data)
    if actual_sha != expected_sha:
        return {"ok": False, "rejection": {
            "source_candidate_id": cid, "name": name, "brand": make, "model": model,
            "source_url": source_url, "original_file": original_file, "download_url": raw_url,
            "license": info["license"], "license_id": info["license_id"],
            "size_bytes": len(data), "sha256": actual_sha, "expected_sha256": expected_sha,
            "reason": "downloaded bytes do not match the upstream SHA-256",
            "download_status": "downloaded_then_rejected", "validation_status": "rejected",
        }}
    if isinstance(expected_size, int) and expected_size > 0 and len(data) != expected_size:
        return {"ok": False, "rejection": {
            "source_candidate_id": cid, "name": name, "brand": make, "model": model,
            "source_url": source_url, "original_file": original_file, "download_url": raw_url,
            "license": info["license"], "license_id": info["license_id"],
            "size_bytes": len(data), "expected_size_bytes": expected_size, "sha256": actual_sha,
            "reason": "downloaded size does not match the upstream catalogue size",
            "download_status": "downloaded_then_rejected", "validation_status": "rejected",
        }}
    glb = parse_glb_bytes(data, f"{make} {model}")
    if not glb.valid or glb.meshes == 0 or glb.triangles <= 0:
        return {"ok": False, "rejection": {
            "source_candidate_id": cid, "name": name, "brand": make, "model": model,
            "source_url": source_url, "original_file": original_file, "download_url": raw_url,
            "license": info["license"], "license_id": info["license_id"],
            "size_bytes": len(data), "sha256": actual_sha,
            "glb_errors": glb.errors, "glb_warnings": glb.warnings[:20],
            "triangle_count": glb.triangles, "mesh_count": glb.meshes,
            "reason": "GLB container/geometry validation failed",
            "download_status": "downloaded_then_rejected", "validation_status": "rejected",
        }}
    api_result = fetch_sketchfab(source_url)
    api_doc = api_result.get("data") if isinstance(api_result.get("data"), dict) else None
    api_license_raw = (api_doc or {}).get("license") if isinstance(api_doc, dict) else None
    api_info = None
    if isinstance(api_license_raw, dict):
        api_info = license_info(api_license_raw.get("fullName") or api_license_raw.get("label"),
                                api_license_raw.get("url"), api_license_raw.get("slug"))
    if api_info and api_info.get("license_id") and not api_info.get("in_allowed_set"):
        return {"ok": False, "rejection": {
            "source_candidate_id": cid, "name": name, "brand": make, "model": model,
            "source_url": source_url, "original_file": original_file, "download_url": raw_url,
            "license": info["license"], "license_id": info["license_id"],
            "sketchfab_license": api_info.get("license"),
            "sketchfab_license_id": api_info.get("license_id"),
            "size_bytes": len(data), "sha256": actual_sha,
            "reason": "Sketchfab API licence is more restrictive than the upstream catalogue entry",
            "download_status": "downloaded_then_rejected", "validation_status": "rejected",
        }}
    year, year_basis, model_years = extract_year(name, credit, api_doc)
    generation = extract_generation(credit, name, (api_doc or {}).get("name"), (api_doc or {}).get("tags"))
    variant = generation or "UNSPECIFIED"
    body_type = candidate.get("bodyType") if isinstance(candidate.get("bodyType"), int) else None
    category_folder, vehicle_category = classify_category(make, model, body_type, year, generation)
    country, country_basis = make_country(make)
    metrics = bbox_metrics(glb.bounds_min, glb.bounds_max)
    detected_parts = detect_parts(glb.parts)
    reasons: list[str] = []
    if glb.triangles < MIN_TRIANGLES:
        reasons.append(f"triangles below {MIN_TRIANGLES}")
    if not metrics["plausible_car_size"]:
        reasons.append("bounding box is not a plausible car size or is missing")
    classification = "A_complete" if not reasons else "B_partial"
    classification_label = "Complete Vehicle Model" if classification == "A_complete" else "Partial Vehicle Model"
    year_label = str(year) if year is not None else "YEAR_UNKNOWN"
    filename = f"{slug(make)}_{slug(model)}_{year_label}_{slug(variant)}.glb"
    if not filename.replace("_", "").replace(".", "").replace("YEARUNKNOWN", ""):
        filename = f"{slug(cid) or 'VEHICLE'}_YEAR_UNKNOWN_UNSPECIFIED.glb"
    vehicle_id = "real-" + (lower_slug(cid) or lower_slug(f"{make}-{model}"))
    asset_id = "REAL-" + (slug(cid) or slug(f"{make}-{model}"))
    coverage_id = lower_slug(f"{make}-{model}") or lower_slug(cid)
    body_style = {0: "Hatchback", 1: "Sedan / Coupe", 2: "SUV / Van", 3: "Pickup"}.get(body_type, "Not stated")
    staging_glb = staging / f"{lower_slug(cid) or 'vehicle'}.glb"
    staging_glb.write_bytes(data)
    thumb = choose_thumbnail(api_doc)
    staging_thumb: Path | None = None
    thumbnail_status = "not_available"
    thumbnail_source_url = None
    if thumb is not None:
        thumb_bytes, thumb_error = request_bytes(str(thumb.get("url")), max_bytes=MAX_THUMB_BYTES,
                                                  timeout=40, retries=2)
        ext = image_extension(thumb_bytes) if thumb_bytes else None
        if thumb_error is None and thumb_bytes is not None and ext:
            staging_thumb = staging / f"thumb_{lower_slug(cid) or 'vehicle'}{ext}"
            staging_thumb.write_bytes(thumb_bytes)
            thumbnail_status = "downloaded"
            thumbnail_source_url = str(thumb.get("url"))
    licence_consistent = None
    if api_info and api_info.get("license_id") and info.get("license_id"):
        licence_consistent = api_info["license_id"] == info["license_id"]
    elif api_result.get("api_checked") and api_info is None:
        licence_consistent = None
    thumbnail_ext = staging_thumb.suffix if staging_thumb else None
    thumbnail_filename = f"{Path(filename).stem}{thumbnail_ext or '.jpg'}"
    record: dict[str, Any] = {
        "source_candidate_id": cid,
        "vehicle_id": vehicle_id,
        "asset_id": asset_id,
        "coverage_id": coverage_id,
        "brand": make,
        "model": model,
        "vehicle_name": f"{make} {model} {year or ''} {variant}".strip(),
        "year": year,
        "year_label": year_label,
        "model_years": model_years or (str(year) if year is not None else None),
        "year_basis": year_basis,
        "generation": generation,
        "variant": variant,
        "body_style": body_style,
        "vehicle_category": vehicle_category,
        "category_folder": category_folder,
        "country": country,
        "country_basis": country_basis,
        "markets": ["international"] + (["iran"] if category_folder.startswith("IRAN_MARKET") else []),
        "source_id": "cadusr-obd-car-models",
        "source_repository": UPSTREAM_REPO_URL,
        "source_catalog_url": UPSTREAM_CATALOG,
        "source_url": source_url,
        "source_page": source_url,
        "download_url": raw_url,
        "original_file": original_file,
        "original_filename": original_file.rsplit("/", 1)[-1],
        "author": candidate.get("author"),
        "credit": credit,
        "license": info["license"],
        "licence": info["license"],
        "license_id": info["license_id"],
        "licence_url": info["license_url"],
        "commercial_use_allowed": info["commercial_use_allowed"],
        "redistribution_allowed": info["redistribution_allowed"],
        "attribution_required": info["attribution_required"],
        "licence_evidence": (
            "Upstream catalogue cadusr/obd-car-models (catalog.json + README) records this entry's "
            "licence and a Sketchfab source URL; the repository README states CC BY / CC BY-SA / CC0 "
            "models permit redistribution with attribution, and its CC BY-NC / CC BY-NC-SA entries "
            "are redistributed with attribution for non-commercial use."
        ),
        "licence_evidence_date": EVIDENCE_DATE,
        "sketchfab_api_checked": bool(api_result.get("api_checked")),
        "sketchfab_api_error": api_result.get("api_error"),
        "sketchfab_api_license": api_info.get("license") if api_info else None,
        "sketchfab_api_license_id": api_info.get("license_id") if api_info else None,
        "sketchfab_api_license_url": api_info.get("license_url") if api_info else None,
        "licence_consistent_with_sketchfab": licence_consistent,
        "classification": classification,
        "classification_label": classification_label,
        "partial_reasons": reasons,
        "validation_status": "valid",
        "geometry_valid": True,
        "glb_errors": glb.errors,
        "glb_warnings": glb.warnings[:30],
        "glb_report": {
            "valid": glb.valid, "gltf_version": glb.gltf_version, "generator": glb.generator,
            "extensions_used": glb.extensions_used, "extensions_required": glb.extensions_required,
            "scenes": glb.scenes, "nodes": glb.nodes, "meshes": glb.meshes,
            "primitives": glb.primitives, "materials": glb.materials, "textures": glb.textures,
            "images": glb.images, "vertices": glb.vertices, "triangles": glb.triangles,
            "embedded_binary_chunk": glb.embedded_binary_chunk,
        },
        "size_bytes": len(data),
        "sha256": actual_sha,
        "vertex_count": glb.vertices,
        "triangle_count": glb.triangles,
        "mesh_count": glb.meshes,
        "primitive_count": glb.primitives,
        "node_count": glb.nodes,
        "scene_count": glb.scenes,
        "material_count": glb.materials,
        "texture_count": glb.textures,
        "image_count": glb.images,
        "texture_available": bool(glb.textures > 0 or glb.images > 0),
        "mesh_names_sample": glb.parts[:40],
        "part_groups_present": [],
        "component_groups_detected_in_mesh_names": detected_parts,
        "x_ray_ready": False,
        "x_ray_status": "not_ready: interior/mechanical parts are not separated in this milestone",
        "bounding_box": metrics,
        "bounding_box_m": metrics["dimensions_m"],
        "conversion_status": "converted_gltf_to_glb" if original_file.lower().endswith(".gltf") else "none_needed_glb",
        "download_status": "downloaded",
        "model_verified": True,
        "verification_level": "glb_container_parsed_and_sha256_verified_from_upstream_catalogue",
        "real_production_vehicle": True,
        "authenticity_evidence": (
            "Make/model come from the upstream cadusr/obd-car-models catalogue entry and its linked "
            "Sketchfab model page; the GLB was SHA-256 verified and parsed. This is source evidence, "
            "not an OEM manufacturing-data verification."
        ),
        "requires_before_x_ray": (
            "Separate real interior, engine, gearbox, chassis, suspension, brakes, wheels, cooling, "
            "exhaust, battery/electrical and body meshes and record their rig evidence."
        ),
        "_filename": filename,
        "_staging_glb": str(staging_glb),
        "_staging_thumb": str(staging_thumb) if staging_thumb else None,
        "_thumbnail_filename": thumbnail_filename,
        "thumbnail_status": thumbnail_status,
        "thumbnail_source_url": thumbnail_source_url,
        "thumbnail_source": "Sketchfab public model thumbnail" if staging_thumb else None,
        "thumbnail_path": None,
        "thumbnail_url": None,
        "thumbnail_asset_name": None,
        "local_path": None,
        "repository_path": None,
        "expected_local_path": None,
        "asset_url": None,
        "release_asset_name": None,
        "release_tag": None,
        "storage": None,
        "metadata_path": None,
        "garage_detail_path": None,
    }
    return {"ok": True, "record": record}


def select_inline_records(records: list[dict[str, Any]], budget: int, max_file: int,
                          existing_inline_bytes: int = 0) -> list[dict[str, Any]]:
    """Pick a diverse inline subset: one per brand first, complete models first."""
    selected: list[dict[str, Any]] = []
    used = existing_inline_bytes
    remaining: list[dict[str, Any]] = []
    for record in records:
        if record.get("storage") == "repository":
            selected.append(record)
        elif record.get("storage") == "github_release":
            continue
        else:
            remaining.append(record)
    if budget - used <= 0:
        return selected
    by_brand: dict[str, list[dict[str, Any]]] = {}
    for record in remaining:
        by_brand.setdefault(norm_text(record.get("brand")), []).append(record)
    for brand in sorted(by_brand):
        queue = by_brand[brand]
        queue.sort(key=lambda r: (r["classification"] != "A_complete", -int(r.get("triangle_count") or 0),
                                  int(r.get("size_bytes") or 0), str(r.get("source_candidate_id"))))
        for record in queue:
            size = int(record.get("size_bytes") or 0)
            if size <= 0 or size > max_file:
                continue
            if used + size <= budget:
                selected.append(record)
                record["_inline_selected"] = True
                used += size
                break
    selected_ids = {r["source_candidate_id"] for r in selected}
    rest = [r for r in remaining if r["source_candidate_id"] not in selected_ids]
    rest.sort(key=lambda r: (r["classification"] != "A_complete", -int(r.get("triangle_count") or 0),
                             int(r.get("size_bytes") or 0), str(r.get("source_candidate_id"))))
    for record in rest:
        size = int(record.get("size_bytes") or 0)
        if size <= 0 or size > max_file:
            continue
        if used + size <= budget:
            selected.append(record)
            record["_inline_selected"] = True
            used += size
    return selected



def strip_internal(record: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in record.items() if not str(k).startswith("_")}


def build_download_sources_markdown(records: list[dict[str, Any]]) -> str:
    lines = [
        "# Real vehicle GLB acquisition — download sources",
        "",
        "Every acquired GLB was downloaded from `cadusr/obd-car-models` and its own "
        "Sketchfab source page is recorded. The upstream SHA-256 was verified before "
        "the file was accepted.",
        "",
        "| Vehicle | Filename | Licence | Upstream download URL | Original source page |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in sorted(records, key=lambda x: (x.get("brand") or "", x.get("model") or "", x.get("filename") or "")):
        lines.append(
            f"| {r.get('brand')} {r.get('model')} {r.get('year_label')} | `{r.get('filename')}` "
            f"| {r.get('licence')} | {r.get('download_url')} | {r.get('source_url')} |"
        )
    lines.append("")
    return "\n".join(lines)


def build_report(manifest: dict[str, Any], validation: dict[str, Any] | None = None) -> str:
    c = manifest["counts"]
    lines = [
        "# Milestone 2 — Real Vehicle GLB Acquisition & GitHub Integration",
        "",
        f"Generated: {manifest.get('generated_on')} · evidence date: {manifest.get('evidence_date')}",
        "",
        "This report is generated from the committed manifest and the files in the repository. "
        "A model is **Complete Vehicle Model** only when its downloaded bytes passed SHA-256 "
        "verification, parsed as a valid GLB with usable geometry, and have a plausible car "
        "bounding box. **X-Ray Ready** is still **not claimed**: the internal parts were not "
        "separated in this milestone.",
        "",
        "## 1. Sources checked",
        "",
        f"- Acquisition catalogue checked: **{c['sources_checked']}** (`{UPSTREAM_REPO}`).",
        f"- Upstream catalogue entries: **{c['upstream_catalog_entries']}**.",
        f"- Entries with a licence in the selected redistributable CC set: **{c['licence_eligible_candidates']}** (CC BY, CC BY-SA, CC0, CC BY-NC, CC BY-NC-SA).",
        f"- Sketchfab model pages checked through the public API: **{c['sketchfab_api_checked']}**.",
        f"- Milestone 1 registry sources already reviewed: **23** (see `07_TOOLS_AND_CONVERSION/Real_Vehicles/data/source_discovery.json`).",
        "",
        "## 2. Real vehicles discovered",
        "",
        f"- Eligible real-brand vehicle candidates: **{c['licence_eligible_candidates']}**.",
        f"- Valid real vehicle GLBs now in the collection: **{c['valid_glb_files']}**.",
        f"- Complete vehicle models: **{c['complete_vehicles']}**.",
        f"- Partial vehicle models: **{c['partial_vehicles']}**.",
        "",
        "## 3. GLB files actually downloaded",
        "",
        f"- GLB files acquired and validated: **{c['glb_files_acquired']}**.",
        f"- Newly downloaded in the last run: **{c['glb_downloaded_new']}**; skipped because already present: **{c['glb_skipped_existing']}**.",
        f"- Total acquired bytes: **{c['total_bytes_acquired']}** ({c['total_bytes_acquired_mb']:.2f} MiB).",
        "",
        "## 4. Converted files",
        "",
        f"- glTF bundles converted to GLB: **{c['converted_files']}**. All other selected source files were already GLB.",
        "",
        "## 5. Valid files",
        "",
        f"- GLBs passing container, SHA-256 and geometry validation: **{c['valid_glb_files']}**.",
        "",
        "## 6. Complete vehicle models",
        "",
        f"- Complete (A) models: **{c['complete_vehicles']}** (>= {MIN_TRIANGLES} triangles and a plausible car bounding box).",
        "",
        "## 7. Partial vehicle models",
        "",
        f"- Partial (B) models: **{c['partial_vehicles']}**; they are stored under `PARTIAL_VEHICLE_MODELS/` and are never counted as Complete.",
        "",
        "## 8. Rejected files",
        "",
        f"- Rejected (C) files/entries: **{c['rejected_files']}** (licence not selected, download failure, checksum/size mismatch or invalid GLB).",
        "",
        "## 9. Duplicate files",
        "",
        f"- Duplicate GLBs quarantined from the collection: **{c['duplicate_files']}** (same SHA-256 or same make/model coverage).",
        "",
        "## 10. Added volume",
        "",
        f"- Inline repository files: **{c['inline_files']}**; Release-only assets: **{c['release_only_files']}**.",
        f"- Bytes committed inline: **{c['inline_bytes']}** ({c['inline_bytes_mb']:.2f} MiB).",
        f"- Total acquired (inline + Release assets): **{c['total_bytes_acquired']}** ({c['total_bytes_acquired_mb']:.2f} MiB).",
        "",
        "## 11. Coverage by brand",
        "",
        "| Brand | Valid GLBs | Complete | Partial |",
        "| --- | ---: | ---: | ---: |",
    ]
    for brand, total in sorted(manifest.get("by_brand", {}).items()):
        complete = manifest.get("by_brand_complete", {}).get(brand, 0)
        partial = manifest.get("by_brand_partial", {}).get(brand, 0)
        lines.append(f"| {brand} | {total} | {complete} | {partial} |")
    lines += [
        "",
        "## 12. Coverage by country and category",
        "",
        "| Country | Valid GLBs |",
        "| --- | ---: |",
    ]
    for country, total in sorted(manifest.get("by_country", {}).items()):
        lines.append(f"| {country} | {total} |")
    lines += ["", "| Category | Valid GLBs |", "| --- | ---: |"]
    for category, total in sorted(manifest.get("by_category", {}).items()):
        lines.append(f"| {category} | {total} |")
    lines += ["", "| Licence | Valid GLBs |", "| --- | ---: |"]
    for licence, total in sorted(manifest.get("by_license", {}).items()):
        lines.append(f"| {licence} | {total} |")
    lines += [
        "",
        "## 13. Viewer and Garage connection",
        "",
        f"- Stable index written for both pages: `{manifest['deliverables']['real_vehicle_index']}`.",
        f"- Viewer page: `{manifest['deliverables']['viewer']}` reads the index and uses the Release `asset_url` when a GLB is not in the git tree.",
        f"- Garage page: `{manifest['deliverables']['garage']}` reads the same index and per-vehicle garage detail records; real models are listed with 0 supported customizations until their separable mesh roles are verified.",
        f"- Integration status: **{manifest.get('viewer_garage_status')}**.",
        "",
        "## 14. CI status",
        "",
        f"- CI status: **{manifest.get('ci_status', 'pending')}**.",
    ]
    if validation:
        lines.append(
            f"- Registry validation: **{validation.get('status')}** "
            f"({validation.get('checks_passed')}/{validation.get('checks_total')} checks, "
            f"{len(validation.get('errors') or [])} errors)."
        )
    lines += [
        "",
        "## 15. Real download sources",
        "",
        "The full per-file list is in [`REPORTS/downloaded_sources.md`](downloaded_sources.md); "
        "the machine-readable source and licence details are in "
        "[`MANIFESTS/real_vehicle_manifest.json`](../MANIFESTS/real_vehicle_manifest.json).",
        "",
        f"Upstream catalogue: {UPSTREAM_CATALOG}",
        "",
        "## Honest limits",
        "",
        "- No model is marked X-Ray Ready: interior, engine, gearbox and other internal parts are not separated yet.",
        "- Complete means full-car geometry was validated; it is not an OEM manufacturing-data verification.",
        "- CC BY / CC BY-SA / CC BY-NC models require attribution; CC BY-SA / CC BY-NC-SA keep share-alike and CC BY-NC / CC BY-NC-SA are non-commercial only as stated in each record; CC0 models do not require attribution.",
        "- Release-only models are stored as GitHub Release assets; the inline subset is also committed under `REAL_VEHICLE_ASSETS/`.",
    ]
    if validation and validation.get("errors"):
        lines += ["", "## Validation errors", ""] + [f"- {e}" for e in validation["errors"][:40]]
    lines.append("")
    return "\n".join(lines)


def write_manifest_and_indexes(manifest: dict[str, Any], records: list[dict[str, Any]]) -> None:
    write_json(MANIFESTS / "real_vehicle_manifest.json", manifest)
    write_json(REPORTS / "licence_report.json", {
        "schema_version": "1.0",
        "generated_on": manifest["generated_on"],
        "evidence_date": manifest["evidence_date"],
        "note": "One entry per acquired model: licence id, licence URL, author, attribution requirement and upstream evidence. Unknown licensing is never in the acquired list.",
        "records": [{
            "vehicle_id": r.get("vehicle_id"), "filename": r.get("filename"),
            "brand": r.get("brand"), "model": r.get("model"),
            "licence": r.get("licence"), "licence_url": r.get("licence_url"),
            "author": r.get("author"), "credit": r.get("credit"),
            "source_url": r.get("source_url"), "download_url": r.get("download_url"),
            "commercial_use_allowed": r.get("commercial_use_allowed"),
            "redistribution_allowed": r.get("redistribution_allowed"),
            "attribution_required": r.get("attribution_required"),
            "licence_evidence": r.get("licence_evidence"),
            "licence_evidence_date": r.get("licence_evidence_date"),
            "sketchfab_api_checked": r.get("sketchfab_api_checked"),
            "sketchfab_api_license": r.get("sketchfab_api_license"),
            "licence_consistent_with_sketchfab": r.get("licence_consistent_with_sketchfab"),
        } for r in records],
    })
    write_json(REPORTS / "coverage_report.json", {
        "schema_version": "1.0",
        "generated_on": manifest["generated_on"],
        "counts": manifest.get("counts", {}),
        "by_brand": manifest.get("by_brand", {}),
        "by_brand_complete": manifest.get("by_brand_complete", {}),
        "by_brand_partial": manifest.get("by_brand_partial", {}),
        "by_country": manifest.get("by_country", {}),
        "by_category": manifest.get("by_category", {}),
        "by_category_folder": manifest.get("by_category_folder", {}),
        "by_license": manifest.get("by_license", {}),
    })
    write_json(REPORTS / "quality_report.json", {
        "schema_version": "1.0",
        "generated_on": manifest["generated_on"],
        "note": "Per-file geometry and quality evidence. X-Ray Ready is false for every model in Milestone 2.",
        "files": [{
            "vehicle_id": r.get("vehicle_id"), "filename": r.get("filename"),
            "classification": r.get("classification"), "classification_label": r.get("classification_label"),
            "partial_reasons": r.get("partial_reasons", []),
            "triangle_count": r.get("triangle_count"), "mesh_count": r.get("mesh_count"),
            "material_count": r.get("material_count"), "texture_count": r.get("texture_count"),
            "texture_available": r.get("texture_available"),
            "bounding_box": r.get("bounding_box"),
            "x_ray_ready": r.get("x_ray_ready"),
            "thumbnail_path": r.get("thumbnail_path"),
            "storage": r.get("storage"), "sha256": r.get("sha256"),
        } for r in records],
    })
    write_json(REPORTS / "incomplete_models_report.json", {
        "schema_version": "1.0",
        "generated_on": manifest["generated_on"],
        "count": sum(1 for r in records if r.get("classification") == "B_partial"),
        "note": "Partial Vehicle Models are real files that fail the complete threshold (triangles or car-size bounds); they are never counted as Complete.",
        "models": [{
            "vehicle_id": r.get("vehicle_id"), "filename": r.get("filename"),
            "brand": r.get("brand"), "model": r.get("model"),
            "partial_reasons": r.get("partial_reasons", []),
            "triangle_count": r.get("triangle_count"),
            "bounding_box": r.get("bounding_box"),
            "x_ray_ready": r.get("x_ray_ready"),
        } for r in records if r.get("classification") == "B_partial"],
    })
    write_json(MANIFESTS / "acquisition_sources.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "evidence_date": manifest["evidence_date"],
        "sources": manifest.get("sources", []),
        "license_policy": {
            "accepted": ["CC-BY-4.0", "CC-BY-SA-4.0", "CC0-1.0", "CC-BY-NC-4.0", "CC-BY-NC-SA-4.0"],
            "note": "All accepted licences allow redistribution; CC BY-NC and CC BY-NC-SA are marked commercial_use_allowed=false. UNKNOWN is never assumed permitted.",
        },
        "counts": manifest.get("counts", {}),
    })
    index_vehicles = []
    for record in sorted(records, key=lambda r: (r.get("brand") or "", r.get("model") or "", r.get("filename") or "")):
        glb = {
            "file": record.get("local_path") or record.get("expected_local_path"),
            "local_path": record.get("local_path"),
            "asset_url": record.get("asset_url"),
            "licence": record.get("licence"),
            "licence_basis": "upstream_catalogue_and_sketchfab_licence",
            "licence_url": record.get("licence_url"),
            "sha256": record.get("sha256"),
            "bytes": record.get("size_bytes"),
            "nodes": record.get("node_count"),
            "meshes": record.get("mesh_count"),
            "triangles": record.get("triangle_count"),
            "source": "cadusr/obd-car-models",
            "source_url": record.get("source_url"),
            "source_page": record.get("source_url"),
            "asset_id": record.get("asset_id"),
            "match_kind": "source_catalog_real_brand",
            "classification": record.get("classification"),
            "x_ray_ready": False,
        }
        index_vehicles.append({
            "vehicle_id": record.get("vehicle_id"),
            "asset_id": record.get("asset_id"),
            "manufacturer": record.get("brand"),
            "brand": record.get("brand"),
            "model": record.get("model"),
            "generation": record.get("generation") or record.get("year_label"),
            "model_years": record.get("model_years") or record.get("year_label"),
            "body_style": record.get("body_style"),
            "category": record.get("vehicle_category"),
            "category_folder": record.get("category_folder"),
            "fuel": "Electric / Hybrid" if record.get("category_folder") == "ELECTRIC_HYBRID" else "Not stated",
            "country": record.get("country"),
            "region": "World",
            "catalog_vehicle": False,
            "availability": "glb_only",
            "images": [],
            "glb": glb,
            "metadata_path": record.get("metadata_path"),
            "directory": record.get("storage_folder"),
            "name": record.get("vehicle_name"),
            "license": record.get("licence"),
            "local_path": record.get("local_path"),
            "asset_url": record.get("asset_url"),
            "triangle_count": record.get("triangle_count"),
            "supported_feature_count": 0,
            "compatibility_score": 5,
            "detail_path": record.get("garage_detail_path"),
            "thumbnail_path": record.get("thumbnail_path"),
            "thumbnail_url": record.get("thumbnail_url"),
            "classification": record.get("classification"),
            "x_ray_ready": False,
            "market_tags": record.get("markets", []),
        })
    write_json(MANIFESTS / "real_vehicle_index.json", {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Real_Vehicles/acquire_real_vehicles.py",
        "note": "Real-brand vehicle GLBs acquired in Milestone 2. Viewer and Garage read this index. "
                "X-Ray Ready is false; Complete Vehicle Model means validated full-car geometry.",
        "counts": {
            "vehicles": len(index_vehicles),
            "complete_vehicles": sum(1 for r in records if r.get("classification") == "A_complete"),
            "partial_vehicles": sum(1 for r in records if r.get("classification") == "B_partial"),
            "x_ray_ready": 0,
            "release_only": sum(1 for r in records if r.get("storage") == "github_release"),
            "inline": sum(1 for r in records if r.get("storage") == "repository"),
        },
        "vehicles": index_vehicles,
    })
    for record in records:
        meta_path = record.get("metadata_path")
        if meta_path:
            write_json(ROOT / meta_path, strip_internal(record))
        detail_path = record.get("garage_detail_path")
        if detail_path:
            detail = {
                "schema_version": "1.0",
                "asset_id": record.get("asset_id"),
                "vehicle_id": record.get("vehicle_id"),
                "name": record.get("vehicle_name"),
                "brand": record.get("brand"),
                "vehicle_model": record.get("model"),
                "year": record.get("year"),
                "license": record.get("licence"),
                "commercial_use_permitted": record.get("commercial_use_allowed"),
                "local_path": record.get("local_path"),
                "asset_url": record.get("asset_url"),
                "triangle_count": record.get("triangle_count"),
                "mesh_count": record.get("mesh_count"),
                "gltf_nodes": record.get("node_count"),
                "accuracy_class": "C",
                "accuracy_notes": "Real-brand GLB from the upstream source catalogue; not an OEM measurement model.",
                "mesh_names": record.get("mesh_names_sample", []),
                "roles": {},
                "supported_feature_count": 0,
                "compatibility_score": 5,
                "fitment": None,
                "source_url": record.get("source_url"),
                "download_url": record.get("download_url"),
                "licence": record.get("licence"),
                "licence_url": record.get("licence_url"),
                "attribution": record.get("author"),
                "credit": record.get("credit"),
                "x_ray_ready": False,
                "classification": record.get("classification"),
            }
            write_json(ROOT / detail_path, detail)


def finalize_report(ci_status: str) -> int:
    manifest = load_json(MANIFESTS / "real_vehicle_manifest.json")
    if not isinstance(manifest, dict):
        print("ERROR: no real vehicle manifest to finalize")
        return 1
    validation = load_json(REPORTS / "validation_report.json")
    manifest["ci_status"] = ci_status
    manifest["milestone_2_status"] = "complete_after_ci" if ci_status == "passed" else f"ci_{ci_status}"
    manifest["milestone_2_complete"] = ci_status == "passed"
    manifest["phase_complete"] = False
    if isinstance(validation, dict):
        manifest["validation_status"] = validation.get("status")
        manifest["validation_checks"] = {"passed": validation.get("checks_passed"),
                                         "total": validation.get("checks_total")}
    records = [r for r in manifest.get("vehicles", []) if isinstance(r, dict)]
    write_json(MANIFESTS / "real_vehicle_manifest.json", manifest)
    write_text(REPORTS / "MILESTONE_2_REPORT.md", build_report(manifest, validation))
    print(f"Finalized Milestone 2 report with CI status {ci_status}.")
    return 0


def inventory_only(catalog: dict[str, Any]) -> int:
    models = catalog.get("models") or []
    allowed = []
    rejected = []
    total_bytes = 0
    for candidate in models:
        info = license_info(candidate.get("license"), candidate.get("licenseUrl"))
        if not info["in_allowed_set"]:
            rejected.append({
                "source_candidate_id": candidate.get("id"), "name": candidate.get("name"),
                "make": candidate.get("make"), "license": candidate.get("license"),
                "license_id": info["license_id"], "reason": "licence not in selected redistributable CC set",
            })
            continue
        allowed.append({
            "source_candidate_id": candidate.get("id"), "name": candidate.get("name"),
            "make": candidate.get("make"), "file": candidate.get("file"),
            "size_bytes": candidate.get("sizeBytes"), "sha256": candidate.get("sha256"),
            "license": info["license"], "license_id": info["license_id"],
        })
        if isinstance(candidate.get("sizeBytes"), int):
            total_bytes += candidate["sizeBytes"]
    payload = {
        "schema_version": "1.0", "generated_on": now_iso(), "source_catalog": UPSTREAM_CATALOG,
        "upstream_catalog_entries": len(models),
        "licence_eligible_candidates": len(allowed),
        "licence_ineligible_candidates": len(rejected),
        "total_eligible_size_bytes": total_bytes,
        "total_eligible_size_mb": round(total_bytes / 1048576, 2),
        "allowed_candidates": sorted(allowed, key=lambda x: (x.get("size_bytes") or 0)),
        "ineligible_candidates": rejected,
    }
    write_json(REPORTS / "source_inventory.json", payload)
    print(f"Inventory: {len(models)} upstream, {len(allowed)} licence-eligible, "
          f"{len(rejected)} licence-ineligible, {total_bytes / 1048576:.2f} MiB eligible.")
    return 0


def acquire(args: argparse.Namespace) -> int:
    catalog, catalog_error = request_json(UPSTREAM_CATALOG, max_bytes=4_000_000)
    if catalog_error is not None or catalog is None:
        print(f"ERROR: could not read upstream catalogue: {catalog_error}")
        return 1
    models = catalog.get("models")
    if not isinstance(models, list) or not models:
        print("ERROR: upstream catalogue has no models list")
        return 1
    if args.inventory_only:
        return inventory_only(catalog)
    MANIFESTS.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    THUMBS.mkdir(parents=True, exist_ok=True)
    GARAGE_DETAILS.mkdir(parents=True, exist_ok=True)
    VEHICLE_DETAILS.mkdir(parents=True, exist_ok=True)
    staging = Path(args.staging_dir or "/tmp/real_vehicle_staging").resolve()
    staging.mkdir(parents=True, exist_ok=True)
    existing_manifest = load_json(MANIFESTS / "real_vehicle_manifest.json") or {}
    existing_records = [r for r in (existing_manifest.get("vehicles") or []) if isinstance(r, dict)]
    existing_by_cid = {str(r.get("source_candidate_id")): r for r in existing_records if r.get("source_candidate_id")}
    existing_names_file = Path(args.existing_release_assets_file) if args.existing_release_assets_file else None
    existing_asset_names: set[str] = set()
    if existing_names_file and existing_names_file.is_file():
        existing_asset_names = {line.strip() for line in existing_names_file.read_text(encoding="utf-8").splitlines() if line.strip()}
    print(f"Starting acquisition: {len(models)} upstream entries, {len(existing_records)} existing records, "
          f"{len(existing_asset_names)} release asset names actually present on GitHub.")

    valid_candidates: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    reused_ids: set[str] = set()
    to_process: list[tuple[int, dict[str, Any]]] = []
    # A manifest written before the Sketchfab UID parser fix has almost no API
    # checks; refresh it once by re-acquiring, then future runs reuse records.
    force_run = bool(args.force)
    if not force_run and len(existing_records) > 20 and int(existing_manifest.get("counts", {}).get("sketchfab_api_checked", 0)) <= 1:
        force_run = True
        print("Manifest has too few Sketchfab API checks; forcing one metadata refresh run.")
    for index, candidate in enumerate(models):
        cid = str(candidate.get("id") or "").strip()
        existing = existing_by_cid.get(cid)
        if existing and not force_run and existing_record_usable(existing):
            rec = json.loads(json.dumps(existing))
            rec["_reused"] = True
            rec["download_status"] = "skipped_existing"
            rec["_staging_glb"] = None
            rec["_staging_thumb"] = None
            rec["_filename"] = (rec.get("filename") or rec.get("release_asset_name")
                                or (Path(rec.get("local_path")).name if rec.get("local_path") else None)
                                or (Path(rec.get("asset_url")).name if rec.get("asset_url") else None))
            valid_candidates.append(rec)
            reused_ids.add(cid)
        else:
            to_process.append((index, candidate))
    print(f"Reusable existing records: {len(valid_candidates)}; to process: {len(to_process)}.")

    results: list[tuple[int, dict[str, Any]]] = []
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = {pool.submit(process_candidate, candidate, staging, args.max_file_bytes): index
                   for index, candidate in to_process}
        for future in as_completed(futures):
            index = futures[future]
            try:
                results.append((index, future.result()))
            except Exception as exc:  # noqa: BLE001 - keep going through the catalogue
                candidate = models[index]
                results.append((index, {"ok": False, "rejection": {
                    "source_candidate_id": candidate.get("id"), "name": candidate.get("name"),
                    "brand": candidate.get("make"), "reason": f"unexpected worker error: {exc}",
                    "download_status": "error", "validation_status": "rejected",
                }}))
    results.sort(key=lambda item: item[0])
    for _index, result in results:
        if result.get("ok"):
            valid_candidates.append(result["record"])
        else:
            rejected.append(result["rejection"])

    # Deduplicate SHA-256 and make/model coverage; keep the best/existing record.
    valid_candidates.sort(key=lambda r: (
        0 if r.get("storage") == "repository" else 1 if r.get("_reused") else 2,
        0 if r.get("classification") == "A_complete" else 1,
        -int(r.get("triangle_count") or 0),
        str(r.get("source_candidate_id") or ""),
    ))
    seen_sha: dict[str, str] = {}
    seen_coverage: dict[str, str] = {}
    valid_records: list[dict[str, Any]] = []
    duplicates: list[dict[str, Any]] = []
    for record in valid_candidates:
        sha = record.get("sha256")
        coverage = record.get("coverage_id") or lower_slug(f"{record.get('brand')}-{record.get('model')}")
        duplicate_of = None
        duplicate_reason = None
        if sha in seen_sha:
            duplicate_of = seen_sha[sha]
            duplicate_reason = "same_sha256"
        elif coverage in seen_coverage:
            duplicate_of = seen_coverage[coverage]
            duplicate_reason = "same_make_model_coverage"
        else:
            seen_sha[sha] = record.get("vehicle_id") or record.get("source_candidate_id") or "unknown"
            seen_coverage[coverage] = record.get("vehicle_id") or record.get("source_candidate_id") or "unknown"
        if duplicate_of:
            dup = strip_internal(record)
            dup["duplicate_of"] = duplicate_of
            dup["duplicate_reason"] = duplicate_reason
            dup["validation_status"] = "duplicate"
            duplicates.append(dup)
        else:
            valid_records.append(record)

    existing_inline_bytes = sum(int(r.get("size_bytes") or 0) for r in valid_records if r.get("storage") == "repository")
    new_records = [r for r in valid_records if r.get("storage") not in {"repository", "github_release"}]
    select_inline_records(new_records, args.inline_budget_bytes, args.inline_max_file_bytes, existing_inline_bytes)
    for record in new_records:
        record["storage"] = "repository" if record.get("_inline_selected") else "github_release"

    # Resolve final names/paths; preserve existing repository files.
    used_names: set[str] = set()
    for record in sorted(valid_records, key=lambda r: (r.get("brand") or "", r.get("model") or "", str(r.get("source_candidate_id")))):
        existing_local = record.get("local_path") if record.get("storage") == "repository" else None
        if existing_local and (ROOT / existing_local).is_file():
            filename = Path(existing_local).name
        else:
            filename = record.get("_filename") or record.get("filename") or record.get("release_asset_name")
            if not filename:
                filename = f"{slug(record.get('brand'))}_{slug(record.get('model'))}_{record.get('year_label') or 'YEAR_UNKNOWN'}_{slug(record.get('variant') or 'UNSPECIFIED')}.glb"
        if filename in used_names:
            stem, suffix = Path(filename).stem, Path(filename).suffix
            filename = f"{stem}_{str(record.get('sha256') or '').upper()[:8]}{suffix}"
        used_names.add(filename)
        record["filename"] = filename
        message = None
        if record.get("storage") == "repository" and existing_local and (ROOT / existing_local).is_file():
            record["local_path"] = existing_local
            record["repository_path"] = existing_local
            record["expected_local_path"] = existing_local
            record["release_asset_name"] = record.get("release_asset_name") or filename
        else:
            folder_group = record.get("category_folder") or "PASSENGER_CARS"
            if record.get("classification") == "B_partial":
                folder_group = "PARTIAL_VEHICLE_MODELS/" + folder_group
            rel = (Path("REAL_VEHICLE_ASSETS") / folder_group / slug(record.get("brand")) /
                   slug(record.get("model")) / filename).as_posix()
            record["storage_folder"] = folder_group
            record["expected_local_path"] = rel
            record["release_asset_name"] = record.get("release_asset_name") or filename
            if record.get("storage") == "repository":
                record["local_path"] = rel
                record["repository_path"] = rel
            else:
                record["local_path"] = None
                record["repository_path"] = None
        record["release_tag"] = record.get("release_tag") or args.release_tag
        record["asset_url"] = (record.get("asset_url") if str(record.get("asset_url") or "").startswith(RELEASE_URL_BASE)
                               else RELEASE_URL_BASE + urllib.parse.quote(str(record.get("release_tag"))) + "/" +
                               urllib.parse.quote(str(record.get("release_asset_name"))))
        record["storage_folder"] = record.get("storage_folder") or record.get("category_folder")
        record["metadata_path"] = f"REAL_VEHICLE_ASSETS/MANIFESTS/vehicles/{record.get('vehicle_id')}.json"
        record["garage_detail_path"] = f"REAL_VEHICLE_ASSETS/MANIFESTS/garage/{record.get('asset_id')}.json"

    # Write inline GLBs to the repository tree.
    for record in valid_records:
        if record.get("storage") != "repository":
            continue
        dest = ROOT / str(record["local_path"])
        dest.parent.mkdir(parents=True, exist_ok=True)
        staging_glb = record.get("_staging_glb")
        if staging_glb and Path(staging_glb).is_file():
            if not dest.is_file():
                shutil.copyfile(staging_glb, dest)
            elif dest.stat().st_size != int(record.get("size_bytes") or 0):
                shutil.copyfile(staging_glb, dest)
        if not dest.is_file():
            print(f"WARNING: inline GLB missing after copy: {dest}")

    # Thumbnails: keep real source thumbnails and record their local and Release URLs.
    for record in valid_records:
        existing_thumb_path = record.get("thumbnail_path")
        if existing_thumb_path and (ROOT / existing_thumb_path).is_file():
            thumb_rel = existing_thumb_path
        else:
            staging_thumb = record.get("_staging_thumb")
            if staging_thumb and Path(staging_thumb).is_file():
                thumb_ext = Path(staging_thumb).suffix or ".jpg"
                thumb_name = Path(str(record["filename"])).stem + thumb_ext
                thumb_rel = (Path("REAL_VEHICLE_ASSETS") / "THUMBNAILS" / thumb_name).as_posix()
                (ROOT / thumb_rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(staging_thumb, ROOT / thumb_rel)
                record["thumbnail_path"] = thumb_rel
                record["thumbnail_status"] = "downloaded"
            else:
                thumb_rel = existing_thumb_path if existing_thumb_path else None
        record["thumbnail_path"] = thumb_rel
        if record.get("thumbnail_status") == "downloaded" or thumb_rel:
            thumb_name = "PREVIEW_" + Path(str(record.get("thumbnail_path") or record["filename"])).stem + (
                Path(str(record.get("thumbnail_path"))).suffix if record.get("thumbnail_path") else ".jpg")
            record["thumbnail_asset_name"] = record.get("thumbnail_asset_name") or thumb_name
            record["thumbnail_url"] = (record.get("thumbnail_url") if str(record.get("thumbnail_url") or "").startswith(RELEASE_URL_BASE)
                                       else RELEASE_URL_BASE + urllib.parse.quote(str(record.get("release_tag"))) + "/" +
                                       urllib.parse.quote(str(record.get("thumbnail_asset_name"))))
        else:
            record["thumbnail_asset_name"] = None
            record["thumbnail_url"] = None

    # Remove stale inline GLBs/thumbnails from an earlier selection so every
    # file under REAL_VEHICLE_ASSETS is accounted for by the manifest.
    expected_glbs = {(ROOT / str(r["local_path"])).resolve() for r in valid_records if r.get("local_path")}
    for stale in list(REAL.rglob("*.glb")):
        if stale.resolve() not in expected_glbs:
            try:
                stale.unlink()
                print(f"Removed stale inline GLB: {stale.relative_to(ROOT)}")
            except OSError:
                pass
    expected_thumbs = {(ROOT / str(r["thumbnail_path"])).resolve() for r in valid_records if r.get("thumbnail_path")}
    if THUMBS.is_dir():
        for stale in list(THUMBS.iterdir()):
            if stale.is_file() and stale.resolve() not in expected_thumbs:
                try:
                    stale.unlink()
                    print(f"Removed stale thumbnail: {stale.relative_to(ROOT)}")
                except OSError:
                    pass

    # Repair a missing GitHub Release asset for a reused record without
    # re-downloading records whose Release asset is actually present.
    repaired_assets: list[str] = []
    for record in valid_records:
        asset_name = str(record.get("release_asset_name") or record.get("filename") or "")
        if not asset_name or asset_name in existing_asset_names:
            continue
        has_path = ((record.get("local_path") and (ROOT / str(record["local_path"])).is_file())
                    or (record.get("_staging_glb") and Path(str(record["_staging_glb"])).is_file()))
        if has_path:
            continue
        url = str(record.get("download_url") or "")
        expected_sha = str(record.get("sha256") or "")
        if not url:
            continue
        print(f"Release asset missing on GitHub; repairing {asset_name} from {url}")
        data, error = request_bytes(url, max_bytes=args.max_file_bytes, timeout=90, retries=4)
        if error is not None or data is None:
            print(f"WARNING: repair download failed for {asset_name}: {error}")
            continue
        if sha256_bytes(data) != expected_sha:
            print(f"WARNING: repair download SHA-256 mismatch for {asset_name}")
            continue
        repair_path = staging / f"repair_{lower_slug(record.get('vehicle_id'))}.glb"
        repair_path.write_bytes(data)
        record["_staging_glb"] = str(repair_path)
        repaired_assets.append(asset_name)

    # Build Release upload list (new assets and any asset name not already on the Release).
    uploads: list[dict[str, Any]] = []
    release_manifest: list[dict[str, Any]] = []
    for record in valid_records:
        asset_name = str(record.get("release_asset_name") or record.get("filename") or "")
        glb_value = record.get("asset_url")
        release_manifest.append({
            "asset_name": asset_name, "vehicle_id": record.get("vehicle_id"),
            "kind": "vehicle_glb", "sha256": record.get("sha256"),
            "size_bytes": record.get("size_bytes"), "asset_url": glb_value,
            "local_path": record.get("local_path"), "storage": record.get("storage"),
        })
        if asset_name and asset_name not in existing_asset_names:
            path = None
            if record.get("local_path") and (ROOT / str(record["local_path"])).is_file():
                path = str((ROOT / str(record["local_path"])).resolve())
            elif record.get("_staging_glb") and Path(str(record["_staging_glb"])).is_file():
                path = str(Path(str(record["_staging_glb"])).resolve())
            if path:
                uploads.append({
                    "asset_name": asset_name, "path": path, "kind": "vehicle_glb",
                    "sha256": record.get("sha256"), "vehicle_id": record.get("vehicle_id"),
                })
        thumb_name = record.get("thumbnail_asset_name")
        if thumb_name:
            release_manifest.append({
                "asset_name": thumb_name, "vehicle_id": record.get("vehicle_id"),
                "kind": "thumbnail", "sha256": sha256_file(ROOT / record["thumbnail_path"])
                if record.get("thumbnail_path") and (ROOT / record["thumbnail_path"]).is_file() else None,
                "asset_url": record.get("thumbnail_url"), "local_path": record.get("thumbnail_path"),
            })
            if thumb_name not in existing_asset_names:
                path = None
                if record.get("thumbnail_path") and (ROOT / str(record["thumbnail_path"])).is_file():
                    path = str((ROOT / str(record["thumbnail_path"])).resolve())
                elif record.get("_staging_thumb") and Path(str(record["_staging_thumb"])).is_file():
                    path = str(Path(str(record["_staging_thumb"])).resolve())
                if path:
                    uploads.append({
                        "asset_name": thumb_name, "path": path, "kind": "thumbnail",
                        "sha256": record.get("thumbnail_sha256") or (
                            sha256_file(Path(path)) if Path(path).is_file() else None),
                        "vehicle_id": record.get("vehicle_id"),
                    })
    write_json(REPORTS / "release_upload_files.json", {
        "uploads": uploads, "count": len(uploads), "repaired_asset_names": repaired_assets,
    })
    write_json(REPORTS / "release_asset_manifest.json", {
        "schema_version": "1.0", "generated_on": now_iso(), "release_tag": args.release_tag,
        "count": len(release_manifest), "assets": release_manifest,
    })

    by_brand: dict[str, int] = {}
    by_brand_complete: dict[str, int] = {}
    by_brand_partial: dict[str, int] = {}
    by_country: dict[str, int] = {}
    by_category: dict[str, int] = {}
    by_category_folder: dict[str, int] = {}
    by_license: dict[str, int] = {}
    for record in valid_records:
        brand = str(record.get("brand") or "unknown")
        by_brand[brand] = by_brand.get(brand, 0) + 1
        if record.get("classification") == "A_complete":
            by_brand_complete[brand] = by_brand_complete.get(brand, 0) + 1
        else:
            by_brand_partial[brand] = by_brand_partial.get(brand, 0) + 1
        country = str(record.get("country") or "unknown")
        by_country[country] = by_country.get(country, 0) + 1
        category = str(record.get("vehicle_category") or "unknown")
        by_category[category] = by_category.get(category, 0) + 1
        folder = str(record.get("category_folder") or "unknown")
        by_category_folder[folder] = by_category_folder.get(folder, 0) + 1
        licence = str(record.get("licence") or "unknown")
        by_license[licence] = by_license.get(licence, 0) + 1

    inline_records = [r for r in valid_records if r.get("storage") == "repository"]
    release_records = [r for r in valid_records if r.get("storage") != "repository"]
    inline_bytes = sum(int(r.get("size_bytes") or 0) for r in inline_records)
    total_bytes = sum(int(r.get("size_bytes") or 0) for r in valid_records)
    new_downloaded = [r for r in valid_records if r.get("download_status") == "downloaded"]
    skipped_existing = [r for r in valid_records if r.get("download_status") == "skipped_existing"]
    converted = [r for r in valid_records if r.get("conversion_status") == "converted_gltf_to_glb"]
    counts = {
        "sources_checked": 1,
        "upstream_catalog_entries": len(models),
        "licence_eligible_candidates": sum(1 for m in models if license_info(m.get("license"), m.get("licenseUrl"))["in_allowed_set"]),
        "sketchfab_api_checked": sum(1 for r in valid_records if r.get("sketchfab_api_checked")),
        "glb_files_acquired": len(valid_records),
        "glb_downloaded_new": len(new_downloaded),
        "glb_skipped_existing": len(skipped_existing),
        "new_bytes_added": sum(int(r.get("size_bytes") or 0) for r in new_downloaded),
        "new_bytes_added_mb": round(sum(int(r.get("size_bytes") or 0) for r in new_downloaded) / 1048576, 2),
        "total_bytes_acquired": total_bytes,
        "total_bytes_acquired_mb": round(total_bytes / 1048576, 2),
        "inline_bytes": inline_bytes,
        "inline_bytes_mb": round(inline_bytes / 1048576, 2),
        "valid_glb_files": len(valid_records),
        "complete_vehicles": sum(1 for r in valid_records if r.get("classification") == "A_complete"),
        "partial_vehicles": sum(1 for r in valid_records if r.get("classification") == "B_partial"),
        "rejected_files": len(rejected),
        "duplicate_files": len(duplicates),
        "duplicates_detected": len(duplicates),
        "candidates_misleading_generic": sum(
            1 for r in rejected
            if any(tok in norm_text(r.get("name") or "") for tok in ("generic", "concept", "toy", "placeholder"))
        ),
        "converted_files": len(converted),
        "inline_files": len(inline_records),
        "release_only_files": len(release_records),
        "thumbnails_available": sum(1 for r in valid_records if r.get("thumbnail_path")),
        "x_ray_ready": 0,
    }
    manifest = {
        "schema_version": "1.0",
        "phase": "real_automotive_glb_master_collection",
        "milestone": "2",
        "title": "Real vehicle GLB acquisition and GitHub integration",
        "generated_by": "07_TOOLS_AND_CONVERSION/Real_Vehicles/acquire_real_vehicles.py",
        "generated_on": now_iso(),
        "evidence_date": EVIDENCE_DATE,
        "source": {
            "repo": UPSTREAM_REPO, "repo_url": UPSTREAM_REPO_URL,
            "catalog_url": UPSTREAM_CATALOG, "branch": UPSTREAM_BRANCH,
            "license_filter": ["CC-BY-4.0", "CC-BY-SA-4.0", "CC0-1.0", "CC-BY-NC-4.0", "CC-BY-NC-SA-4.0"],
        },
        "sources": [{
            "source_id": "cadusr-obd-car-models",
            "name": "obd-car-models — public real-car GLB catalogue",
            "url": UPSTREAM_REPO_URL,
            "catalog_url": UPSTREAM_CATALOG,
            "license_evidence": "Repository README states models are third-party CC BY / CC BY-SA / CC0 / CC BY-NC / CC BY-NC-SA, adapted for mobile; catalog.json records each model's licence, author and Sketchfab source URL.",
            "evidence_date": EVIDENCE_DATE,
            "acquisition_used": True,
        }],
        "counts": counts,
        "by_brand": dict(sorted(by_brand.items())),
        "by_brand_complete": dict(sorted(by_brand_complete.items())),
        "by_brand_partial": dict(sorted(by_brand_partial.items())),
        "by_country": dict(sorted(by_country.items())),
        "by_category": dict(sorted(by_category.items())),
        "by_category_folder": dict(sorted(by_category_folder.items())),
        "by_license": dict(sorted(by_license.items())),
        "vehicles": [strip_internal(r) for r in sorted(valid_records, key=lambda r: (r.get("brand") or "", r.get("model") or ""))],
        "rejected": rejected,
        "duplicates": duplicates,
        "storage": {
            "release_tag": args.release_tag,
            "release_url": f"https://github.com/{OWN_REPO}/releases/tag/{urllib.parse.quote(args.release_tag)}",
            "inline_budget_bytes": args.inline_budget_bytes,
            "inline_max_file_bytes": args.inline_max_file_bytes,
            "inline_files": len(inline_records),
            "release_only_files": len(release_records),
        },
        "viewer_garage_status": "index_written_for_viewer_and_garage",
        "viewer_garage": {
            "viewer_page": "viewer/index.html",
            "garage_page": "garage/index.html",
            "index_path": "REAL_VEHICLE_ASSETS/MANIFESTS/real_vehicle_index.json",
            "garage_detail_dir": "REAL_VEHICLE_ASSETS/MANIFESTS/garage",
            "note": "Real vehicles are listed as GLB-only models; no customization roles are claimed until separable meshes are verified.",
        },
        "deliverables": {
            "real_vehicle_manifest": "REAL_VEHICLE_ASSETS/MANIFESTS/real_vehicle_manifest.json",
            "real_vehicle_index": "REAL_VEHICLE_ASSETS/MANIFESTS/real_vehicle_index.json",
            "acquisition_sources": "REAL_VEHICLE_ASSETS/MANIFESTS/acquisition_sources.json",
            "validation_report": "REAL_VEHICLE_ASSETS/REPORTS/validation_report.json",
            "report": "REAL_VEHICLE_ASSETS/REPORTS/MILESTONE_2_REPORT.md",
            "licence_report": "REAL_VEHICLE_ASSETS/REPORTS/licence_report.json",
            "coverage_report": "REAL_VEHICLE_ASSETS/REPORTS/coverage_report.json",
            "quality_report": "REAL_VEHICLE_ASSETS/REPORTS/quality_report.json",
            "incomplete_models_report": "REAL_VEHICLE_ASSETS/REPORTS/incomplete_models_report.json",
            "downloaded_sources": "REAL_VEHICLE_ASSETS/REPORTS/downloaded_sources.md",
            "release_upload_files": "REAL_VEHICLE_ASSETS/REPORTS/release_upload_files.json",
            "release_asset_manifest": "REAL_VEHICLE_ASSETS/REPORTS/release_asset_manifest.json",
            "viewer": "viewer/index.html",
            "garage": "garage/index.html",
        },
        "phase_complete": False,
        "milestone_2_status": "pending_ci_validation",
        "milestone_2_complete": False,
        "ci_status": "pending",
        "limitations": [
            "No model is X-Ray Ready in Milestone 2; internal parts are not separated yet.",
            "Complete means validated full-car geometry, not OEM manufacturing-data verification.",
            "CC BY / CC BY-SA / CC BY-NC models require attribution; CC BY-SA / CC BY-NC-SA keep share-alike and CC BY-NC / CC BY-NC-SA are non-commercial only; CC0 models do not require attribution.",
            "Release-only files are GitHub Release assets; the inline subset is also committed under REAL_VEHICLE_ASSETS/.",
        ],
    }
    write_manifest_and_indexes(manifest, valid_records)
    write_text(REPORTS / "downloaded_sources.md", build_download_sources_markdown(valid_records))
    write_text(REPORTS / "MILESTONE_2_REPORT.md", build_report(manifest, None))
    print("Acquisition summary:")
    print(json.dumps(counts, indent=2))
    print(f"Release upload list: {len(uploads)} file(s).")
    if not valid_records:
        print("ERROR: no valid real vehicle GLB was acquired")
        return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-tag", default=RELEASE_TAG_DEFAULT)
    parser.add_argument("--existing-release-assets-file", default=None)
    parser.add_argument("--staging-dir", default="/tmp/real_vehicle_staging")
    parser.add_argument("--inline-budget-bytes", type=int, default=DEFAULT_INLINE_BUDGET)
    parser.add_argument("--inline-max-file-bytes", type=int, default=DEFAULT_INLINE_MAX_FILE)
    parser.add_argument("--max-file-bytes", type=int, default=DEFAULT_MAX_FILE)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--inventory-only", action="store_true")
    parser.add_argument("--finalize", action="store_true")
    parser.add_argument("--ci-status", default="pending")
    args = parser.parse_args()
    if args.finalize:
        return finalize_report(args.ci_status)
    return acquire(args)


if __name__ == "__main__":
    raise SystemExit(main())
