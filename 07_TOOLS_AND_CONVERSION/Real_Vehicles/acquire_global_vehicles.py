#!/usr/bin/env python3
"""Global Vehicle GLB Acquisition — expansion milestone pipeline.

Builds a multi-source, continuously rerunnable catalog of real production
vehicles and their 3D assets. It preserves the existing 175 real vehicles and
their metadata, adds new licensed sources (ibnuyahya Indonesian/global packs,
ahnuchen auto-atlas, kayquer CC0 vehicles), builds a global vehicle catalog
from project data + NHTSA vPIC, writes the required reports/manifests, and
publishes a combined Viewer/Garage index.

New assets are uploaded to the GitHub Release ``global-vehicle-glb-v1``; no
new GLB is committed to the git tree. No asset is marked X-Ray Ready.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BASE_DIR = ROOT / "07_TOOLS_AND_CONVERSION" / "Real_Vehicles"
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))
import acquire_real_vehicles as base  # noqa: E402

GLOBAL = ROOT / "GLOBAL_VEHICLE_ASSETS"
MANIFESTS = GLOBAL / "MANIFESTS"
REPORTS = GLOBAL / "REPORTS"
BASELINE_MANIFEST = ROOT / "REAL_VEHICLE_ASSETS" / "MANIFESTS" / "real_vehicle_manifest.json"
DEFAULT_RELEASE_TAG = "global-vehicle-glb-v1"
OWN_REPO = base.OWN_REPO
RELEASE_PREFIX = f"https://github.com/{OWN_REPO}/releases/download/"
EVIDENCE_DATE = datetime.now(timezone.utc).strftime("%Y-%m-%d")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")
USER_AGENT = "Global-Automotive-3D-Assets-global-acquisition/1.0"
MAX_FILE_BYTES = 40 * 1024 * 1024
MIN_TRIANGLES = 1000
LOW_POLY_MAX_TRIANGLES = 20000

CLASSIFICATIONS = [
    "COMPLETE_REAL_VEHICLE", "PARTIAL_REAL_VEHICLE", "LOW_POLY_REAL_VEHICLE",
    "GAME_READY_VEHICLE", "GENERIC_VEHICLE", "CONCEPT_VEHICLE", "UNVERIFIED_VEHICLE",
]
LICENSE_INFO = {
    "CC-BY-4.0": ("https://creativecommons.org/licenses/by/4.0/", True, True, False),
    "CC-BY-SA-4.0": ("https://creativecommons.org/licenses/by-sa/4.0/", True, True, True),
    "CC0-1.0": ("https://creativecommons.org/publicdomain/zero/1.0/", True, False, False),
    "CC-BY-NC-4.0": ("https://creativecommons.org/licenses/by-nc/4.0/", False, True, False),
    "CC-BY-NC-SA-4.0": ("https://creativecommons.org/licenses/by-nc-sa/4.0/", False, True, True),
    "MIT": ("https://opensource.org/license/mit", True, True, False),
    "Apache-2.0": ("https://www.apache.org/licenses/LICENSE-2.0", True, True, False),
    "MPL-2.0": ("https://www.mozilla.org/en-US/MPL/2.0/", True, True, True),
}
CURATED_MAKES = {
    "aston martin": ("Aston Martin", "United Kingdom"), "audi": ("Audi", "Germany"),
    "bentley": ("Bentley", "United Kingdom"), "bmw": ("BMW", "Germany"),
    "byd": ("BYD", "China"), "chevrolet": ("Chevrolet", "United States"),
    "citroen": ("Citroën", "France"), "dacia": ("Dacia", "Romania"),
    "daihatsu": ("Daihatsu", "Japan"), "ferrari": ("Ferrari", "Italy"),
    "fiat": ("Fiat", "Italy"), "ford": ("Ford", "United States"),
    "gmc": ("GMC", "United States"), "gwm": ("GWM", "China"),
    "honda": ("Honda", "Japan"), "hummer": ("Hummer", "United States"),
    "hyundai": ("Hyundai", "South Korea"), "iveco": ("Iveco", "Italy"),
    "jeep": ("Jeep", "United States"), "kia": ("Kia", "South Korea"),
    "lamborghini": ("Lamborghini", "Italy"), "land rover": ("Land Rover", "United Kingdom"),
    "lexus": ("Lexus", "Japan"), "lucid": ("Lucid", "United States"),
    "mazda": ("Mazda", "Japan"), "mclaren": ("McLaren", "United Kingdom"),
    "mercedes": ("Mercedes-Benz", "Germany"),
    "mercedes benz": ("Mercedes-Benz", "Germany"), "mini": ("MINI", "United Kingdom"),
    "vw": ("Volkswagen", "Germany"),
    "mitsubishi": ("Mitsubishi", "Japan"), "nissan": ("Nissan", "Japan"),
    "nio": ("NIO", "China"), "peugeot": ("Peugeot", "France"),
    "polestar": ("Polestar", "Sweden"), "porsche": ("Porsche", "Germany"),
    "renault": ("Renault", "France"), "rolls royce": ("Rolls-Royce", "United Kingdom"),
    "shacman": ("Shacman", "China"), "subaru": ("Subaru", "Japan"),
    "suzuki": ("Suzuki", "Japan"), "tesla": ("Tesla", "United States"),
    "toyota": ("Toyota", "Japan"), "volvo": ("Volvo", "Sweden"),
    "volkswagen": ("Volkswagen", "Germany"), "wuling": ("Wuling", "China"),
    "pindad": ("Pindad", "Indonesia"), "bajaj": ("Bajaj", "India"),
    "vespa": ("Vespa", "Italy"), "yamaha": ("Yamaha", "Japan"),
    "adiputro": ("Adiputro", "Indonesia"), "chery": ("Chery", "China"),
    "geely": ("Geely", "China"), "great wall": ("Great Wall", "China"),
    "iran khodro": ("Iran Khodro", "Iran"), "saipa": ("Saipa", "Iran"),
    "bahman": ("Bahman", "Iran"), "kerman motor": ("Kerman Motor", "Iran"),
    "modiran khodro": ("Modiran Khodro", "Iran"), "zeekr": ("Zeekr", "China"),
    "xpeng": ("XPeng", "China"), "rivian": ("Rivian", "United States"),
}
NON_ROAD_TOKENS = {
    "kapal", "ship", "galleon", "boat", "jukung", "fregat", "korvet", "aircraft",
    "plane", "pesawat", "boeing", "airbus", "atr", "helicopter", "helikopter",
    "glider", "drone", "f15", "f 15", "lokomotif", "kereta", "train", "traincar",
}
GAME_READY_SOURCE_IDS = {"ibnuyahya-pack2"}
GENERIC_HINTS = {"generic", "angkot", "angkutan", "ambulans", "ambulance", "taksi", "taxi",
                 "polisi", "police", "truk", "tank", "bus", "fire", "damkar", "pertamina"}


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
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def github_json(url: str, max_bytes: int = 8_000_000) -> tuple[Any | None, str | None]:
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json, application/vnd.github+json"}
    if GITHUB_TOKEN and "api.github.com" in url:
        headers["Authorization"] = "Bearer " + GITHUB_TOKEN
    last = "request failed"
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(request, timeout=45) as response:
                data = response.read(max_bytes)
                return json.loads(data.decode("utf-8")), None
        except urllib.error.HTTPError as exc:
            if exc.code in (403, 404, 410, 422):
                return None, f"HTTP {exc.code}"
            last = f"HTTP {exc.code}"
        except Exception as exc:  # noqa: BLE001
            last = str(exc)
        if attempt < 2:
            time.sleep(1 + attempt)
    return None, last


def github_tree(repo: str, branch: str) -> list[dict[str, Any]]:
    data, error = github_json(f"https://api.github.com/repos/{repo}/git/trees/{branch}?recursive=1")
    if error or not isinstance(data, dict):
        return []
    return [x for x in data.get("tree", []) if isinstance(x, dict) and x.get("type") == "blob"]


def raw_url(repo: str, branch: str, path: str) -> str:
    return f"https://raw.githubusercontent.com/{repo}/{branch}/" + urllib.parse.quote(path, safe="/")


def first_url(text: str) -> str | None:
    match = re.search(r"https?://[^\s)|]+", str(text or ""))
    if not match:
        return None
    return match.group(0).rstrip(".,;)")


def global_license_info(label: object, url: object = None) -> dict[str, Any]:
    text = base.norm_text(label)
    link = str(url or "").strip().replace("http://", "https://")
    licence_id = None
    if "cc0" in text or "public domain" in text:
        licence_id = "CC0-1.0"
    elif "by nc sa" in text or ("noncommercial" in text and "sharealike" in text):
        licence_id = "CC-BY-NC-SA-4.0"
    elif "by nc" in text or "noncommercial" in text:
        licence_id = "CC-BY-NC-4.0"
    elif "by sa" in text or "sharealike" in text or "share alike" in text:
        licence_id = "CC-BY-SA-4.0"
    elif "cc by" in text or "cc attribution" in text:
        licence_id = "CC-BY-4.0"
    elif "mit" in text:
        licence_id = "MIT"
    elif "apache" in text:
        licence_id = "Apache-2.0"
    if licence_id is None and link:
        low = link.lower()
        if "zero" in low or "publicdomain" in low:
            licence_id = "CC0-1.0"
        elif "by-nc-sa" in low:
            licence_id = "CC-BY-NC-SA-4.0"
        elif "by-nc" in low:
            licence_id = "CC-BY-NC-4.0"
        elif "by-sa" in low:
            licence_id = "CC-BY-SA-4.0"
        elif "/by/" in low:
            licence_id = "CC-BY-4.0"
    if licence_id not in LICENSE_INFO:
        return {"licence": None, "license_id": None, "licence_url": link or None,
                "commercial_use_allowed": None, "redistribution_allowed": None,
                "attribution_required": None, "share_alike_required": None, "supported": False}
    license_url, commercial, attribution, share_alike = LICENSE_INFO[licence_id]
    return {"licence": licence_id, "license_id": licence_id, "licence_url": license_url,
            "commercial_use_allowed": commercial, "redistribution_allowed": True,
            "attribution_required": attribution, "share_alike_required": share_alike,
            "supported": True, "license_raw_text": str(label or "")}


def availability_groups(licence: str | None, commercial: bool | None,
                        attribution: bool | None, share_alike: bool | None) -> list[str]:
    groups = []
    if commercial is True:
        groups.append("commercial_use_permitted")
    elif commercial is False:
        groups.append("non_commercial_only")
    if attribution is True:
        groups.append("attribution_required")
    if share_alike is True or (licence and "SA" in licence):
        groups.append("share_alike_required")
    if licence is None:
        groups.extend(["permission_required", "unknown_rejected"])
    return groups


def make_index() -> dict[str, tuple[str, str | None]]:
    index: dict[str, tuple[str, str | None]] = {}
    for key, (display, country) in CURATED_MAKES.items():
        index[base.norm_text(key)] = (display, country)
    project_makers = load_json(ROOT / "data" / "manufacturers" / "index.json") or {}
    for item in (project_makers.get("manufacturers") or []) if isinstance(project_makers, dict) else []:
        key = base.norm_text(item.get("name") or item.get("id"))
        if key:
            index.setdefault(key, (str(item.get("name") or item.get("id")), item.get("country")))
    nhtsa, error = base.request_json("https://vpic.nhtsa.dot.gov/api/vehicles/GetMakesForVehicleType/car?format=json")
    if not error and isinstance(nhtsa, dict):
        for item in nhtsa.get("Results") or []:
            name = str(item.get("MakeName") or "").strip()
            if not name:
                continue
            display = name.title().replace(" Bmw ", " BMW ").replace(" Bmw", " BMW")
            if base.norm_text(name) == "mercedes benz":
                display = "Mercedes-Benz"
            if base.norm_text(name) == "rolls royce":
                display = "Rolls-Royce"
            if base.norm_text(name) == "aston martin":
                display = "Aston Martin"
            index.setdefault(base.norm_text(name), (display, None))
    return index


def identify_vehicle(name: str, known: dict[str, tuple[str, str | None]]) -> tuple[str, str, str | None, bool]:
    text = base.norm_text(name)
    candidates = sorted(known.items(), key=lambda kv: len(kv[0]), reverse=True)
    for key, (display, country) in candidates:
        if not key or len(key) < 2:
            continue
        if re.search(r"(?<![a-z0-9])" + re.escape(key) + r"(?![a-z0-9])", text):
            model = re.sub(r"(?<![a-z0-9])" + re.escape(key) + r"(?![a-z0-9])", " ", name, flags=re.IGNORECASE)
            model = re.sub(r"[\(\)]", " ", model)
            model = re.sub(r"\s+", " ", model).strip(" -_/")
            return display, model or str(name), country, True
    return "Generic", str(name), None, False


def parse_markdown_rows(text: str) -> list[dict[str, str]]:
    headers: list[str] | None = None
    rows: list[dict[str, str]] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line.startswith("|") or not line.endswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if all(re.fullmatch(r":?-{2,}:?", c or "") for c in cells):
            continue
        if headers is None:
            headers = [base.norm_text(c) for c in cells]
            continue
        if len(cells) != len(headers):
            continue
        row = dict(zip(headers, cells))
        if row.get(headers[0]):
            rows.append(row)
    return rows


def clean_md(value: str) -> str:
    value = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", str(value or ""))
    return re.sub(r"[`*]", "", value).strip()


def candidate_from_pack(repo: str, branch: str, source_id: str, row: dict[str, str],
                        tree_paths: set[str], thumb_map: dict[str, str],
                        known: dict[str, tuple[str, str | None]]) -> dict[str, Any] | None:
    keys = list(row.keys())
    cid = clean_md(row.get(keys[0], ""))
    if not cid:
        return None
    name = clean_md(row.get("model") or row.get("name") or "")
    if not name:
        return None
    lower = base.norm_text(name + " " + cid)
    if any(base.has_token(lower, token) for token in NON_ROAD_TOKENS):
        return None
    licence_text = clean_md(row.get("license") or "")
    author = clean_md(row.get("attribution") or row.get("creator") or "")
    source_field = row.get("original") or row.get("source") or ""
    source_url = first_url(source_field) or first_url(author) or f"https://github.com/{repo}"
    lic = global_license_info(licence_text, first_url(source_field))
    if not lic["supported"]:
        return None
    file_path = f"glb/{cid}.glb"
    if tree_paths and file_path not in tree_paths:
        return None
    brand, model, country, is_real = identify_vehicle(name, known)
    if not is_real and (lic["commercial_use_allowed"] is False and "nc" in str(lic["licence"]).lower()):
        # still keep generic non-commercial
        pass
    return {
        "source_id": source_id, "source_repo": repo, "source_branch": branch,
        "source_candidate_id": cid, "source_name": name, "brand": brand, "model": model,
        "country_hint": country, "is_real": is_real, "is_concept": False,
        "source_kind": "indonesian_vehicle_pack" if source_id.endswith("pack1") else "global_vehicle_pack",
        "file_path": file_path, "download_url": raw_url(repo, branch, file_path),
        "source_url": source_url, "author": author or "See CREDITS.md",
        "credit": f"{author} — {licence_text}",
        "licence_info": lic, "licence_evidence": f"{repo}: CREDITS.md row {cid} states license: {licence_text}; original source: {source_url}",
        "thumbnail_url": thumb_map.get(cid), "original_filename": f"{cid}.glb",
        "source_page": f"https://github.com/{repo}/blob/{branch}/CREDITS.md",
    }


def build_pack_candidates(repo: str, branch: str, source_id: str, known: dict[str, tuple[str, str | None]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    tree = github_tree(repo, branch)
    tree_paths = {str(x.get("path")) for x in tree}
    thumb_map: dict[str, str] = {}
    for item in tree:
        path = str(item.get("path") or "")
        if path.startswith("thumbs/") and path.lower().endswith((".webp", ".jpg", ".jpeg", ".png")):
            stem = Path(path).stem
            thumb_map.setdefault(stem, raw_url(repo, branch, path))
    credits_url = raw_url(repo, branch, "CREDITS.md")
    data, error = base.request_bytes(credits_url, max_bytes=2_000_000, timeout=45, retries=2)
    if error or data is None:
        return [], {"source_id": source_id, "repo": repo, "error": error or "no CREDITS.md"}
    rows = parse_markdown_rows(data.decode("utf-8", errors="replace"))
    candidates = []
    rejected = []
    for row in rows:
        cand = candidate_from_pack(repo, branch, source_id, row, tree_paths, thumb_map, known)
        if cand:
            candidates.append(cand)
        else:
            rejected.append({"source_id": source_id, "row": row.get(list(row.keys())[0]), "reason": "non-road, unsupported licence or missing file"})
    return candidates, {"source_id": source_id, "repo": repo, "credits_url": credits_url,
                         "rows": len(rows), "candidates": len(candidates),
                         "skipped_rows": len(rejected), "skipped_sample": rejected[:12],
                         "tree_files": len(tree)}


def auto_atlas_candidate(known: dict[str, tuple[str, str | None]]) -> dict[str, Any]:
    source_url = "https://sketchfab.com/3d-models/tesla-2018-model-3-5ef9b845aaf44203b6d04e2c677e444f"
    lic = global_license_info("CC-BY-4.0")
    thumb = None
    api = base.fetch_sketchfab(source_url)
    if api.get("api_checked") and isinstance(api.get("data"), dict):
        item = base.choose_thumbnail(api["data"])
        if item:
            thumb = item.get("url")
    brand, model, country, is_real = identify_vehicle("Tesla Model 3 2018", known)
    return {
        "source_id": "ahnuchen-auto-atlas", "source_repo": "ahnuchen/auto-atlas",
        "source_branch": "master", "source_candidate_id": "tesla-model-3-2018",
        "source_name": "Tesla Model 3 2018", "brand": brand, "model": model,
        "country_hint": country, "is_real": is_real, "is_concept": False,
        "source_kind": "open_car_atlas",
        "file_path": "public/models/tesla_2018_model_3.glb",
        "download_url": raw_url("ahnuchen/auto-atlas", "master", "public/models/tesla_2018_model_3.glb"),
        "source_url": source_url, "author": "Ameer Studio (uchiha.321abc)",
        "credit": "Tesla Model 3 2018 by Ameer Studio — CC BY 4.0 (auto-atlas README/src/data/models.ts)",
        "licence_info": lic,
        "licence_evidence": "ahnuchen/auto-atlas src/data/models.ts declares the Tesla Model 3 2018 model CC BY 4.0 and links the Sketchfab source; repository README lists the same model.",
        "thumbnail_url": thumb, "original_filename": "tesla_2018_model_3.glb",
        "source_page": "https://github.com/ahnuchen/auto-atlas/blob/master/src/data/models.ts",
    }


def kayquer_candidates(known: dict[str, tuple[str, str | None]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    repo, branch = "kayquer/rally-cars-low-poly-3d-models", "main"
    data, error = base.request_bytes(raw_url(repo, branch, "catalog.json"), max_bytes=2_000_000, timeout=45, retries=2)
    if error or data is None:
        return [], {"source_id": "kayquer-rally-cars", "repo": repo, "error": error or "no catalog.json"}
    try:
        doc = json.loads(data.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        return [], {"source_id": "kayquer-rally-cars", "repo": repo, "error": str(exc)}
    items = doc if isinstance(doc, list) else (doc.get("cars") or doc.get("models") or [])
    lic = global_license_info("CC0-1.0")
    candidates = []
    for item in items:
        if not isinstance(item, dict):
            continue
        cid = str(item.get("id") or item.get("file") or "").strip()
        if not cid:
            continue
        file_path = str(item.get("file") or item.get("model") or f"models/{cid}.glb").lstrip("/")
        preview = str(item.get("preview") or item.get("thumbnail") or f"previews/{cid}.jpg").lstrip("/")
        name = str(item.get("name") or item.get("nome") or cid)
        candidates.append({
            "source_id": "kayquer-rally-cars", "source_repo": repo, "source_branch": branch,
            "source_candidate_id": cid, "source_name": name, "brand": "Fictional",
            "model": name, "country_hint": None, "is_real": False, "is_concept": True,
            "source_kind": "fictional_low_poly_rally_pack",
            "file_path": file_path, "download_url": raw_url(repo, branch, file_path),
            "source_url": f"https://github.com/{repo}", "author": "Kayque Rotondo",
            "credit": f"{name} — CC0 1.0 (fictional low-poly rally car; made-up brand/model)",
            "licence_info": lic,
            "licence_evidence": "kayquer/rally-cars-low-poly-3d-models README and LICENSE state CC0 1.0 and say the cars, brands and names are fictional.",
            "thumbnail_url": raw_url(repo, branch, preview), "original_filename": Path(file_path).name,
            "source_page": f"https://github.com/{repo}/blob/{branch}/README.md",
        })
    return candidates, {"source_id": "kayquer-rally-cars", "repo": repo, "catalog_url": raw_url(repo, branch, "catalog.json"),
                         "rows": len(items), "candidates": len(candidates),
                         "note": "All 89 are fictional low-poly rally cars; classified CONCEPT_VEHICLE, never counted as real production vehicles."}



def body_type_from_name(name: str) -> int | None:
    text = base.norm_text(name)
    if any(base.has_token(text, t) for t in ("pickup", "truck", "truk", "van", "bus", "minivan", "box")):
        return 3
    if any(base.has_token(text, t) for t in ("suv", "offroad", "off road", "crossover")):
        return 2
    if any(base.has_token(text, t) for t in ("hatchback", "hatch", "compact")):
        return 0
    if any(base.has_token(text, t) for t in ("sedan", "coupe", "convertible", "roadster", "wagon", "sport")):
        return 1
    return None


def extract_year_any(name: str, credit: str, source_url: str) -> tuple[int | None, str, str | None]:
    year, basis, years = base.extract_year(name, credit, None)
    if year is not None:
        return year, basis, years
    year, basis, years = base.extract_year(source_url, "", None)
    if year is not None:
        return year, "source_url", years
    return None, "not_stated", None


def adapt_existing() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    manifest = load_json(BASELINE_MANIFEST) or {}
    records = []
    for old in manifest.get("vehicles") or []:
        if not isinstance(old, dict):
            continue
        rec = copy.deepcopy(old)
        old_class = str(old.get("classification") or "")
        primary = "COMPLETE_REAL_VEHICLE" if old_class == "A_complete" else "PARTIAL_REAL_VEHICLE"
        rec["milestone_2_classification"] = old_class
        rec["global_classification"] = primary
        tags = [primary]
        if int(old.get("triangle_count") or 0) <= LOW_POLY_MAX_TRIANGLES:
            tags.append("LOW_POLY_REAL_VEHICLE")
        rec["classifications"] = tags
        rec["availability_groups"] = availability_groups(
            old.get("licence"), old.get("commercial_use_allowed"),
            old.get("attribution_required"), "SA" in str(old.get("licence") or ""),
        )
        rec["share_alike_required"] = "SA" in str(old.get("licence") or "")
        rec["asset_origin"] = "existing_milestone_2"
        rec["source_id"] = old.get("source_id") or "cadusr-obd-car-models"
        rec["source_candidate_id"] = old.get("source_candidate_id") or old.get("vehicle_id")
        rec["source_repo"] = old.get("source_repository") or "cadusr/obd-car-models"
        rec["model_year"] = old.get("year")
        rec["year_label"] = old.get("year_label") or (str(old.get("year")) if old.get("year") else "YEAR_UNKNOWN")
        rec["thumbnail_url"] = old.get("thumbnail_url")
        rec["thumbnail_path"] = old.get("thumbnail_path")
        rec["publication_status"] = "preserved_existing"
        rec["real_production_vehicle"] = old.get("real_production_vehicle") is True
        records.append(rec)
    return records, manifest


def process_global_candidate(cand: dict[str, Any], staging: Path, args: argparse.Namespace) -> dict[str, Any]:
    cid = str(cand["source_candidate_id"])
    url = str(cand["download_url"])
    data, error = base.request_bytes(url, max_bytes=args.max_file_bytes, timeout=90, retries=4)
    if error is not None or data is None:
        return {"ok": False, "rejection": {
            "source_id": cand.get("source_id"), "source_candidate_id": cid,
            "source_name": cand.get("source_name"), "brand": cand.get("brand"),
            "model": cand.get("model"), "download_url": url,
            "reason": f"download failed: {error or 'empty response'}",
            "download_status": "download_failed", "validation_status": "rejected",
        }}
    sha = base.sha256_bytes(data)
    glb = base.parse_glb_bytes(data, f"{cand.get('brand')} {cand.get('model')}")
    if not glb.valid or glb.meshes == 0 or glb.triangles <= 0:
        return {"ok": False, "rejection": {
            "source_id": cand.get("source_id"), "source_candidate_id": cid,
            "source_name": cand.get("source_name"), "brand": cand.get("brand"),
            "model": cand.get("model"), "download_url": url, "sha256": sha,
            "size_bytes": len(data), "reason": "GLB validation failed: " + "; ".join(glb.errors[:3]),
            "glb_errors": glb.errors, "download_status": "downloaded_then_rejected",
            "validation_status": "rejected",
        }}
    name = str(cand.get("source_name") or "")
    brand = str(cand.get("brand") or "Generic")
    model = str(cand.get("model") or name)
    is_real = bool(cand.get("is_real"))
    is_concept = bool(cand.get("is_concept"))
    year, year_basis, model_years = extract_year_any(name, str(cand.get("credit") or ""), str(cand.get("source_url") or ""))
    generation = base.extract_generation(
        str(cand.get("source_page") or ""), str(cand.get("source_url") or ""), name,
        str(cand.get("source_candidate_id") or ""), str(cand.get("credit") or ""),
    )
    variant = generation or "UNSPECIFIED"
    metrics = base.bbox_metrics(glb.bounds_min, glb.bounds_max)
    partial_reasons: list[str] = []
    if is_concept:
        primary = "CONCEPT_VEHICLE"
        classifications = ["CONCEPT_VEHICLE"]
        vehicle_category = "Concept / fictional vehicle"
        category_folder = "CONCEPT_VEHICLES"
        real_flag = False
        model_verified = True
    elif not is_real:
        primary = "GENERIC_VEHICLE"
        classifications = ["GENERIC_VEHICLE"]
        vehicle_category = "Generic vehicle"
        category_folder = "GENERIC_VEHICLES"
        real_flag = False
        model_verified = True
    else:
        if glb.triangles < MIN_TRIANGLES:
            partial_reasons.append(f"triangles below {MIN_TRIANGLES}")
        if not metrics["plausible_car_size"]:
            partial_reasons.append("bounding box is not a plausible car size or is missing")
        primary = "COMPLETE_REAL_VEHICLE" if not partial_reasons else "PARTIAL_REAL_VEHICLE"
        classifications = [primary]
        if glb.triangles <= LOW_POLY_MAX_TRIANGLES:
            classifications.append("LOW_POLY_REAL_VEHICLE")
        if cand.get("source_id") in GAME_READY_SOURCE_IDS:
            classifications.append("GAME_READY_VEHICLE")
        body_type = body_type_from_name(name)
        category_folder, vehicle_category = base.classify_category(brand, model, body_type, year, generation)
        real_flag = True
        model_verified = True
    country = cand.get("country_hint")
    country_basis = "source_credit" if country else "not_stated"
    if not country and real_flag:
        country, country_basis = base.make_country(brand)
    licence = cand["licence_info"]
    source_short = base.lower_slug(cand.get("source_id")) or "source"
    vehicle_id = ("real-" if real_flag else ("concept-" if is_concept else "generic-")) + source_short + "-" + base.lower_slug(cid)
    asset_id = "GLOBAL-" + base.slug(str(cand.get("source_id"))) + "-" + base.slug(cid)
    coverage_id = base.lower_slug(f"{brand}-{model}" + (f"-{year}" if year else ""))
    year_label = str(year) if year else "YEAR_UNKNOWN"
    filename = f"{base.slug(brand)}_{base.slug(model)}_{year_label}_{base.slug(variant)}.glb"
    if len(filename) > 180:
        filename = f"{base.slug(brand)}_{base.slug(model)[:90]}_{year_label}_{base.slug(variant)}.glb"
    staging_path = staging / ((base.lower_slug(asset_id) or "asset") + ".glb")
    staging_path.write_bytes(data)
    groups = availability_groups(licence["licence"], licence["commercial_use_allowed"],
                                 licence["attribution_required"], licence["share_alike_required"])
    record = {
        "source_id": cand.get("source_id"), "source_repo": cand.get("source_repo"),
        "source_branch": cand.get("source_branch"), "source_candidate_id": cid,
        "source_name": name, "source_kind": cand.get("source_kind"),
        "vehicle_id": vehicle_id, "asset_id": asset_id, "coverage_id": coverage_id,
        "brand": brand, "model": model,
        "vehicle_name": f"{brand} {model} {year or ''}".strip(),
        "year": year, "model_year": year, "year_label": year_label,
        "model_years": model_years or (str(year) if year else None), "year_basis": year_basis,
        "generation": generation, "variant": variant,
        "body_style": base.classify_category(brand, model, body_type_from_name(name), year, generation)[1],
        "vehicle_category": vehicle_category, "category_folder": category_folder,
        "country": country, "country_basis": country_basis,
        "markets": ["global"] + (["indonesia"] if "pack1" in str(cand.get("source_id")) else []),
        "source_url": cand.get("source_url"), "source_page": cand.get("source_page"),
        "download_url": url, "original_file": cand.get("original_filename"),
        "original_filename": cand.get("original_filename"), "author": cand.get("author"),
        "credit": cand.get("credit"),
        "license": licence["licence"], "licence": licence["licence"], "license_id": licence["license_id"],
        "licence_url": licence["licence_url"], "license_raw_text": licence.get("license_raw_text"),
        "commercial_use_allowed": licence["commercial_use_allowed"],
        "redistribution_allowed": licence["redistribution_allowed"],
        "attribution_required": licence["attribution_required"],
        "share_alike_required": licence["share_alike_required"],
        "availability_groups": groups,
        "licence_evidence": cand.get("licence_evidence"),
        "licence_evidence_date": EVIDENCE_DATE,
        "classification": primary, "global_classification": primary,
        "classifications": classifications, "partial_reasons": partial_reasons,
        "validation_status": "valid", "geometry_valid": True,
        "glb_errors": glb.errors, "glb_warnings": glb.warnings[:30],
        "glb_report": {
            "valid": glb.valid, "gltf_version": glb.gltf_version, "generator": glb.generator,
            "extensions_used": glb.extensions_used, "extensions_required": glb.extensions_required,
            "scenes": glb.scenes, "nodes": glb.nodes, "meshes": glb.meshes,
            "primitives": glb.primitives, "materials": glb.materials, "textures": glb.textures,
            "images": glb.images, "vertices": glb.vertices, "triangles": glb.triangles,
            "embedded_binary_chunk": glb.embedded_binary_chunk,
        },
        "size_bytes": len(data), "sha256": sha, "vertex_count": glb.vertices,
        "triangle_count": glb.triangles, "mesh_count": glb.meshes,
        "primitive_count": glb.primitives, "node_count": glb.nodes,
        "material_count": glb.materials, "texture_count": glb.textures,
        "image_count": glb.images, "texture_available": bool(glb.textures > 0 or glb.images > 0),
        "mesh_names_sample": glb.parts[:40], "part_groups_present": [],
        "x_ray_ready": False,
        "x_ray_status": "not_ready: interior/mechanical parts are not separated in this milestone",
        "bounding_box": metrics, "bounding_box_m": metrics["dimensions_m"],
        "conversion_status": "none_needed_glb", "download_status": "downloaded",
        "model_verified": model_verified, "real_production_vehicle": real_flag,
        "authenticity_evidence": cand.get("licence_evidence"),
        "requires_before_x_ray": "Separate real interior, engine, gearbox, chassis, suspension, brakes, wheels, cooling, exhaust, battery/electrical and body meshes and record their rig evidence.",
        "storage": "github_release", "local_path": None, "repository_path": None,
        "release_asset_name": None, "release_tag": args.release_tag,
        "asset_url": None, "expected_local_path": None, "filename": None,
        "thumbnail_url": cand.get("thumbnail_url"), "thumbnail_status": "source_thumbnail" if cand.get("thumbnail_url") else "not_available",
        "thumbnail_source": "upstream source thumbnail" if cand.get("thumbnail_url") else None,
        "metadata_path": None, "garage_detail_path": None,
        "asset_origin": "global_expansion", "publication_status": "acquired_release_asset",
        "_staging_glb": str(staging_path), "_filename": filename,
    }
    return {"ok": True, "record": record}


def dedupe_key(record: dict[str, Any]) -> str:
    brand = base.norm_text(record.get("brand"))
    model = base.norm_text(record.get("model"))
    year = record.get("year")
    return f"{brand}|{model}|{year if year is not None else 'unknown'}"


def discover_sources() -> dict[str, Any]:
    queries = [
        "car glb", "vehicle glb models", "car 3d models glb", "car gltf models",
        "vehicle gltf", "low poly cars glb", "car pack glb", "racing car 3d model",
        "car 3d model free", "automotive 3d models glb",
    ]
    github = []
    for query in queries:
        url = "https://api.github.com/search/repositories?q=" + urllib.parse.quote(query) + "&per_page=5&sort=stars"
        data, error = github_json(url)
        if error or not isinstance(data, dict):
            github.append({"query": query, "error": error})
            continue
        items = data.get("items") or []
        github.append({
            "query": query, "total_count": data.get("total_count"),
            "top_repositories": [{
                "full_name": x.get("full_name"), "html_url": x.get("html_url"),
                "description": x.get("description"), "license": (x.get("license") or {}).get("spdx_id") if isinstance(x.get("license"), dict) else None,
                "size_kb": x.get("size"), "pushed_at": x.get("pushed_at"),
            } for x in items],
        })
    hf, hf_error = github_json("https://huggingface.co/api/datasets?search=car%203d&limit=10")
    hf_data = []
    if isinstance(hf, list):
        hf_data = [{"id": x.get("id"), "tags": x.get("tags", []), "downloads": x.get("downloads")} for x in hf]
    sf, sf_error = github_json("https://api.sketchfab.com/v3/search?type=models&q=car&downloadable=true&count=1")
    wiki, wiki_error = github_json(
        "https://commons.wikimedia.org/w/api.php?action=query&list=search&srsearch=car%203d%20glb&format=json&srlimit=5"
    )
    return {
        "github_search_queries": github,
        "huggingface": {"error": hf_error, "datasets": hf_data},
        "sketchfab": {"error": sf_error, "total_count": (sf or {}).get("totalCount") if isinstance(sf, dict) else None,
                      "note": "Downloadable Sketchfab models generally require an authenticated download; the public API is used for metadata/thumbnail evidence only."},
        "wikimedia_commons": {"error": wiki_error,
                              "total_hits": (((wiki or {}).get("query") or {}).get("searchinfo") or {}).get("totalhits") if isinstance(wiki, dict) else None},
        "other_sources_checked": [
            {"source": "Poly Haven API", "status": "checked", "note": "models API available; mostly props/environments, no production car catalogue found in this run."},
            {"source": "Poly Pizza", "status": "api_key_required_or_not_automated", "note": "public site/library investigated; no unauthenticated bulk acquisition adapter added in this run."},
            {"source": "Poly Haven / ambientCG / Blend Swap / CGTrader / TurboSquid / Sketchfab / Free3D / Hum3D / GrabCAD / TraceParts / 3Dfindit / SketchUp 3D Warehouse / OEM portals", "status": "reviewed_in_milestone_1_or_candidate_only", "note": "licence or login checks required before redistribution; not counted as acquired."},
        ],
    }


def build_catalog(known: dict[str, tuple[str, str | None]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    entries: dict[str, dict[str, Any]] = {}

    def add_entry(brand: str, model: str, year: Any = None, generation: Any = None,
                  category: Any = None, fuel: Any = None, country: Any = None, source: str = "") -> None:
        if not brand or not model:
            return
        key = f"{base.norm_text(brand)}|{base.norm_text(model)}"
        if key not in entries:
            entries[key] = {
                "catalog_id": key.replace("|", "-").replace(" ", "-"),
                "brand": brand, "model": model, "year": year, "generation": generation,
                "category": category, "fuel": fuel, "country": country, "sources": [source],
            }
        else:
            e = entries[key]
            if year is not None and e.get("year") is None:
                e["year"] = year
            if generation and not e.get("generation"):
                e["generation"] = generation
            if category and not e.get("category"):
                e["category"] = category
            if fuel and not e.get("fuel"):
                e["fuel"] = fuel
            if country and not e.get("country"):
                e["country"] = country
            if source and source not in e["sources"]:
                e["sources"].append(source)

    collection = load_json(ROOT / "data" / "collection" / "index.json") or {}
    for v in collection.get("vehicles") or []:
        add_entry(v.get("manufacturer") or v.get("brand"), v.get("model"), v.get("model_years"),
                  v.get("generation"), v.get("category"), v.get("fuel"), v.get("country"), "project_collection")
    project_vehicles = load_json(ROOT / "data" / "vehicles" / "index.json") or {}
    for v in project_vehicles.get("vehicles") or []:
        add_entry(v.get("brand") or v.get("manufacturer"), v.get("model"), v.get("model_years") or v.get("year"),
                  v.get("generation"), v.get("category"), v.get("fuel"), v.get("country"), "project_vehicles")
    iran = load_json(ROOT / "data" / "iran_vehicles" / "index.json") or {}
    for v in iran.get("vehicles") or []:
        add_entry(v.get("manufacturer_name") or v.get("brand"), v.get("model"), v.get("model_year"),
                  v.get("generation"), "Iran-market vehicle", v.get("fuel"), "Iran", "project_iran_vehicles")
    makes_doc, makes_error = base.request_json("https://vpic.nhtsa.dot.gov/api/vehicles/GetMakesForVehicleType/car?format=json")
    makes = [str(x.get("MakeName") or "").strip() for x in ((makes_doc or {}).get("Results") or [])] if isinstance(makes_doc, dict) else []
    errors = []
    if makes_error:
        errors.append(f"NHTSA makes: {makes_error}")

    def fetch_models(make: str) -> tuple[str, list[str], str | None]:
        url = "https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/" + urllib.parse.quote(make) + "?format=json"
        data, error = base.request_json(url, max_bytes=2_000_000, timeout=30)
        if error or not isinstance(data, dict):
            return make, [], error or "no response"
        names = [str(x.get("Model_Name") or "").strip() for x in data.get("Results") or [] if x.get("Model_Name")]
        return make, names, None

    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(fetch_models, make) for make in makes if make]
        for future in as_completed(futures):
            try:
                make, names, error = future.result()
            except Exception as exc:  # noqa: BLE001
                errors.append(str(exc))
                continue
            if error:
                errors.append(f"{make}: {error}")
                continue
            brand, _model_name, country, _is_real = identify_vehicle(make, known)
            for model_name in names:
                add_entry(brand or make.title(), model_name, None, None, "Car", None, country, "nhtsa_vpic")
    return list(entries.values()), {
        "entries": len(entries), "nhtsa_makes": len(makes), "nhtsa_errors": errors[:20],
        "sources": ["project_collection", "project_vehicles", "project_iran_vehicles", "nhtsa_vpic"],
    }


def match_catalog_to_assets(catalog: list[dict[str, Any]], records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    by_key = {}
    for r in records:
        if r.get("real_production_vehicle") is not True:
            continue
        brand = base.norm_text(r.get("brand"))
        model = base.norm_text(r.get("model"))
        by_key.setdefault((brand, model), []).append(r)
    covered = []
    missing = []
    for entry in catalog:
        key = (base.norm_text(entry.get("brand")), base.norm_text(entry.get("model")))
        matches = by_key.get(key, [])
        if not matches:
            entry_brand, entry_model = key
            for (ab, am), recs in by_key.items():
                if ab != entry_brand:
                    continue
                if am and entry_model and (am in entry_model or entry_model in am):
                    matches = recs
                    break
        if matches:
            covered.append({"catalog_id": entry.get("catalog_id"), "brand": entry.get("brand"),
                            "model": entry.get("model"), "year": entry.get("year"),
                            "vehicle_ids": [m.get("vehicle_id") for m in matches]})
        else:
            missing.append(entry)
    return covered, missing


def build_reports(manifest: dict[str, Any], records: list[dict[str, Any]],
                  catalog: list[dict[str, Any]], missing: list[dict[str, Any]],
                  sources_report: dict[str, Any], catalog_meta: dict[str, Any],
                  rejections: list[dict[str, Any]], duplicates: list[dict[str, Any]]) -> None:
    counts = manifest["counts"]
    write_json(MANIFESTS / "global_vehicle_manifest.json", manifest)
    write_json(MANIFESTS / "global_vehicle_catalog.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "counts": {"vehicles": len(catalog), **catalog_meta},
        "vehicles": catalog,
    })
    write_json(MANIFESTS / "global_vehicle_missing.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "count": len(missing),
        "vehicles": [{"brand": m.get("brand"), "model": m.get("model"), "year": m.get("year"),
                      "generation": m.get("generation"), "category": m.get("category"),
                      "country": m.get("country"), "sources": m.get("sources")} for m in missing],
    })
    write_json(MANIFESTS / "global_asset_sources.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "acquisition_sources": manifest.get("sources", []),
        "source_discovery": sources_report,
        "catalog_build": catalog_meta,
        "candidate_notes": [
            {"repo": "jeanpx/glb-cars", "status": "candidate_not_acquired", "reason": "4 real-brand GLBs (Audi Q7, Lamborghini Gallardo, Chevrolet Corvette ZR1 x2) but repository states no licence."},
            {"repo": "harmasctl/3dmodel-car", "status": "candidate_not_acquired", "reason": "BMW 1M and BMW M4 F82 GLBs, but no licence file or README licence statement."},
            {"repo": "moizahmad418/aventador-3d-configurator", "status": "candidate_not_acquired", "reason": "MIT repository licence, but README says model files came from tf3dm.com; per-model asset licence not established."},
            {"repo": "sebastianvasquezechavarria1234/car-showcase-3d-three.js", "status": "candidate_not_acquired", "reason": "Ford Mustang GT3-77 GLB; no licence stated."},
            {"repo": "Touhid-HZ/shooter-asset-library", "status": "candidate_not_acquired_bulk", "reason": "CC0 library with 480 generic low-poly vehicles; kept separate from real production vehicles and not bulk-downloaded in this run."},
        ],
    })
    write_json(REPORTS / "global_vehicle_manifest.json", manifest)
    write_json(REPORTS / "global_acquisition_report.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"], "counts": counts,
        "rejections": rejections, "duplicates": duplicates,
    })
    write_json(REPORTS / "global_quality_report.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"], "counts": counts,
        "files": [{
            "vehicle_id": r.get("vehicle_id"), "filename": r.get("filename"),
            "source_id": r.get("source_id"), "classification": r.get("global_classification"),
            "classifications": r.get("classifications", []), "triangle_count": r.get("triangle_count"),
            "mesh_count": r.get("mesh_count"), "material_count": r.get("material_count"),
            "texture_count": r.get("texture_count"), "bounding_box": r.get("bounding_box"),
            "sha256": r.get("sha256"), "size_bytes": r.get("size_bytes"),
            "x_ray_ready": r.get("x_ray_ready"), "storage": r.get("storage"),
        } for r in records],
    })
    write_json(REPORTS / "global_license_report.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "by_license": manifest.get("by_license", {}),
        "by_availability_group": manifest.get("by_availability_group", {}),
        "records": [{
            "vehicle_id": r.get("vehicle_id"), "filename": r.get("filename"),
            "brand": r.get("brand"), "model": r.get("model"), "source_id": r.get("source_id"),
            "licence": r.get("licence"), "licence_url": r.get("licence_url"),
            "author": r.get("author"), "source_url": r.get("source_url"),
            "commercial_use_allowed": r.get("commercial_use_allowed"),
            "redistribution_allowed": r.get("redistribution_allowed"),
            "attribution_required": r.get("attribution_required"),
            "share_alike_required": r.get("share_alike_required"),
            "availability_groups": r.get("availability_groups", []),
            "licence_evidence": r.get("licence_evidence"),
        } for r in records],
    })
    write_json(REPORTS / "global_coverage_report.json", {
        "schema_version": "1.0", "generated_on": manifest["generated_on"],
        "counts": counts, "by_brand": manifest.get("by_brand", {}),
        "by_country": manifest.get("by_country", {}), "by_category": manifest.get("by_category", {}),
        "by_classification": manifest.get("by_classification", {}),
        "by_year": manifest.get("by_year", {}), "by_generation": manifest.get("by_generation", {}),
        "catalog_counts": catalog_meta, "missing_count": len(missing),
    })
    # Markdown reports
    lines = [
        "# Global Vehicle Coverage Report", "",
        f"Generated: {manifest['generated_on']} · evidence date: {EVIDENCE_DATE}", "",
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
        f"- Missing catalog vehicles: **{len(missing)}** of **{len(catalog)}** catalog entries",
        f"- Failed downloads: **{counts['failed_downloads']}**",
        f"- Broken asset URLs: **{counts['broken_asset_urls']}** (verified by Release listing in CI)",
        f"- Verified GLB bytes: **{counts['verified_glb_bytes']}** ({counts['verified_glb_bytes_mb']:.2f} MiB)",
        "", "## Real vehicles by brand", "", "| Brand | Real models |", "| --- | ---: |",
    ]
    for brand, n in sorted(manifest.get("by_brand", {}).items()):
        lines.append(f"| {brand} | {n} |")
    lines += ["", "## By country", "", "| Country | Models |", "| --- | ---: |"]
    for country, n in sorted(manifest.get("by_country", {}).items()):
        lines.append(f"| {country} | {n} |")
    lines += ["", "## By classification", "", "| Classification | Models |", "| --- | ---: |"]
    for cls, n in sorted(manifest.get("by_classification", {}).items()):
        lines.append(f"| {cls} | {n} |")
    write_text(REPORTS / "GLOBAL_VEHICLE_COVERAGE_REPORT.md", "\n".join(lines) + "\n")

    miss_lines = [
        "# Global Vehicle Missing Models", "",
        f"Generated: {manifest['generated_on']}", "",
        f"The discovery catalog contains **{len(catalog)}** vehicle entries; **{len(missing)}** have no acquired real GLB yet.",
        "A missing entry is not claimed as covered. Catalog sources: " + ", ".join(catalog_meta.get("sources", [])),
        "", "| Brand | Model | Year | Category | Country | Catalog sources |", "| --- | --- | --- | --- | --- | --- |",
    ]
    for m in missing:
        miss_lines.append(f"| {m.get('brand')} | {m.get('model')} | {m.get('year') or ''} | {m.get('category') or ''} | {m.get('country') or ''} | {', '.join(m.get('sources') or [])} |")
    write_text(REPORTS / "GLOBAL_VEHICLE_MISSING_MODELS.md", "\n".join(miss_lines) + "\n")

    src_lines = [
        "# Global Asset Source Report", "",
        f"Generated: {manifest['generated_on']}", "",
        "## Acquisition sources", "",
        "| Source | URL | Used | Licence/evidence | Models acquired |", "| --- | --- | --- | --- | ---: |",
    ]
    for s in manifest.get("sources", []):
        src_lines.append(f"| {s.get('source_id')} | {s.get('url')} | {s.get('acquisition_used')} | {s.get('license_evidence')} | {s.get('acquired_models', 0)} |")
    src_lines += ["", "## Automated discovery queries", "",
                   f"GitHub repository queries run: **{len(sources_report.get('github_search_queries', []))}**.",
                   f"Hugging Face datasets returned: **{len((sources_report.get('huggingface') or {}).get('datasets', []))}**.",
                   f"Sketchfab downloadable-car total reported: **{(sources_report.get('sketchfab') or {}).get('total_count')}**.",
                   f"Wikimedia Commons hits: **{(sources_report.get('wikimedia_commons') or {}).get('total_hits')}**.", "",
                   "## Candidate sources not acquired", ""]
    for item in (sources_report.get("candidate_notes") or []):
        src_lines.append(f"- `{item.get('repo')}` — {item.get('status')}: {item.get('reason')}")
    src_lines += ["", "## Source status", ""]
    for item in (sources_report.get("other_sources_checked") or []):
        src_lines.append(f"- {item.get('source')} — {item.get('status')}: {item.get('note')}")
    write_text(REPORTS / "GLOBAL_ASSET_SOURCE_REPORT.md", "\n".join(src_lines) + "\n")

    q_lines = [
        "# Global GLB Quality Report", "",
        f"Generated: {manifest['generated_on']}", "",
        f"- Validated GLB files: **{counts['valid_glb_files']}**",
        f"- Complete real: **{counts['complete_real_vehicle_models']}**",
        f"- Partial real: **{counts['partial_real_vehicle_models']}**",
        f"- Generic: **{counts['generic_vehicle_models']}**; Concept/fictional: **{counts['concept_vehicle_models']}**",
        f"- Low-poly real tag: **{counts.get('low_poly_real_vehicles', 0)}**; Game-ready tag: **{counts.get('game_ready_vehicles', 0)}**",
        f"- X-Ray Ready: **0** (internal parts not separated yet)",
        f"- Verified bytes: **{counts['verified_glb_bytes']}**",
        "", "`x_ray_ready` is false for every file; no hollow model is claimed X-Ray Ready.", "",
        "See `global_quality_report.json` for every file's triangle/mesh/material/texture/bounds values.",
    ]
    write_text(REPORTS / "GLOBAL_GLB_QUALITY_REPORT.md", "\n".join(q_lines) + "\n")

    lic_lines = [
        "# Global License Report", "",
        f"Generated: {manifest['generated_on']}", "",
        "| Licence | Models |", "| --- | ---: |",
    ]
    for lic, n in sorted(manifest.get("by_license", {}).items()):
        lic_lines.append(f"| {lic} | {n} |")
    lic_lines += ["", "## Availability groups (non-exclusive)", "", "| Group | Models |", "| --- | ---: |"]
    for group, n in sorted(manifest.get("by_availability_group", {}).items()):
        lic_lines.append(f"| {group} | {n} |")
    lic_lines += ["", "Unknown licensing is never assumed permitted; rejected/unknown entries stay outside the acquired manifest.", "",
                  "Per-asset attribution, licence URL and evidence are in `global_license_report.json` and `global_vehicle_manifest.json`."]
    write_text(REPORTS / "GLOBAL_LICENSE_REPORT.md", "\n".join(lic_lines) + "\n")

    acq_lines = [
        "# Global Acquisition Report", "",
        f"Generated: {manifest['generated_on']} · release tag: `{manifest['release_tag']}`", "",
        f"- Total records: **{len(records)}** (existing preserved: **{counts['preserved_existing_records']}**, new global assets: **{counts['new_acquired_records']}**)",
        f"- New GLBs uploaded to Release overall: **{counts['new_acquired_records']}**; newly downloaded in this run: **{counts.get('new_acquired_this_run', 0)}**; failed downloads: **{counts['failed_downloads']}**; rejected: **{len(rejections)}**; duplicates: **{len(duplicates)}**",
        f"- Total verified bytes: **{counts['verified_glb_bytes']}**",
        "", "## Failed/rejected entries", "",
    ]
    for item in rejections[:60]:
        acq_lines.append(f"- `{item.get('source_id')}/{item.get('source_candidate_id')}` ({item.get('source_name')}): {item.get('reason')}")
    if len(rejections) > 60:
        acq_lines.append(f"- … {len(rejections) - 60} more in global_acquisition_report.json")
    acq_lines += ["", "## Duplicate detection", ""]
    for item in duplicates[:40]:
        acq_lines.append(f"- `{item.get('source_id')}/{item.get('source_candidate_id')}` duplicate_of `{item.get('duplicate_of')}`")
    if len(duplicates) > 40:
        acq_lines.append(f"- … {len(duplicates) - 40} more in global_acquisition_report.json")
    write_text(REPORTS / "GLOBAL_ACQUISITION_REPORT.md", "\n".join(acq_lines) + "\n")



def build_global_index(records: list[dict[str, Any]]) -> dict[str, Any]:
    entries = []
    for r in records:
        classification = r.get("global_classification") or r.get("classification")
        groups = r.get("availability_groups") or availability_groups(
            r.get("licence"), r.get("commercial_use_allowed"),
            r.get("attribution_required"), "SA" in str(r.get("licence") or ""),
        )
        year = r.get("year")
        model_years = r.get("model_years") or (str(year) if year is not None else None)
        glb = {
            "file": r.get("local_path") or r.get("expected_local_path"),
            "local_path": r.get("local_path"),
            "asset_url": r.get("asset_url"),
            "licence": r.get("licence"),
            "licence_basis": "registered_source_licence_evidence",
            "licence_url": r.get("licence_url"),
            "sha256": r.get("sha256"), "bytes": r.get("size_bytes"),
            "nodes": r.get("node_count"), "meshes": r.get("mesh_count"),
            "triangles": r.get("triangle_count"),
            "source": r.get("source_id"), "source_url": r.get("source_url"),
            "source_page": r.get("source_page") or r.get("source_url"),
            "asset_id": r.get("asset_id"), "match_kind": "source_catalog_real_brand" if r.get("real_production_vehicle") else "generic_or_concept_source",
            "classification": classification, "x_ray_ready": False,
        }
        entries.append({
            "vehicle_id": r.get("vehicle_id"), "asset_id": r.get("asset_id"),
            "manufacturer": r.get("brand"), "brand": r.get("brand"), "model": r.get("model"),
            "generation": r.get("generation") or r.get("year_label") or "UNSPECIFIED",
            "model_years": model_years,
            "year": year,
            "body_style": r.get("body_style"),
            "category": r.get("vehicle_category") or r.get("category"),
            "category_folder": r.get("category_folder"),
            "fuel": "Electric / Hybrid" if r.get("category_folder") == "ELECTRIC_HYBRID" else "Not stated",
            "country": r.get("country"), "region": "Global", "catalog_vehicle": False,
            "availability": "glb_only", "images": [], "glb": glb,
            "metadata_path": r.get("metadata_path"),
            "directory": r.get("storage_folder") or r.get("category_folder"),
            "name": r.get("vehicle_name") or f"{r.get('brand')} {r.get('model')}",
            "license": r.get("licence"), "local_path": r.get("local_path"),
            "asset_url": r.get("asset_url"), "triangle_count": r.get("triangle_count"),
            "mesh_count": r.get("mesh_count"), "material_count": r.get("material_count"),
            "texture_count": r.get("texture_count"),
            "license_url": r.get("licence_url"), "source_url": r.get("source_url"),
            "author": r.get("author"), "credit": r.get("credit"),
            "licence_evidence": r.get("licence_evidence"),
            "supported_feature_count": 0, "compatibility_score": 5,
            "detail_path": r.get("garage_detail_path"),
            "thumbnail_path": r.get("thumbnail_path"), "thumbnail_url": r.get("thumbnail_url"),
            "classification": classification,
            "global_classification": classification,
            "classifications": r.get("classifications", [classification]),
            "availability_groups": groups,
            "source_id": r.get("source_id"), "source_url": r.get("source_url"),
            "x_ray_ready": False, "market_tags": r.get("markets", []),
        })
    entries.sort(key=lambda x: (str(x.get("brand") or ""), str(x.get("model") or ""), str(x.get("year") or "")))
    return {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Real_Vehicles/acquire_global_vehicles.py",
        "note": "Global real + generic/concept vehicle index. Viewer and Garage read this index. X-Ray Ready is false everywhere.",
        "counts": {
            "vehicles": len(entries),
            "real": sum(1 for r in records if r.get("real_production_vehicle") is True),
            "complete_real": sum(1 for r in records if r.get("global_classification") == "COMPLETE_REAL_VEHICLE"),
            "partial_real": sum(1 for r in records if r.get("global_classification") == "PARTIAL_REAL_VEHICLE"),
            "generic": sum(1 for r in records if r.get("global_classification") == "GENERIC_VEHICLE"),
            "concept": sum(1 for r in records if r.get("global_classification") == "CONCEPT_VEHICLE"),
            "x_ray_ready": 0,
        },
        "vehicles": entries,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-tag", default=DEFAULT_RELEASE_TAG)
    parser.add_argument("--existing-release-assets-file", default=None)
    parser.add_argument("--staging-dir", default="/tmp/global_vehicle_staging")
    parser.add_argument("--max-file-bytes", type=int, default=MAX_FILE_BYTES)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--skip-source-discovery", action="store_true")
    args = parser.parse_args()
    MANIFESTS.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    staging = Path(args.staging_dir).resolve()
    staging.mkdir(parents=True, exist_ok=True)
    previous = load_json(MANIFESTS / "global_vehicle_manifest.json")
    if isinstance(previous, dict) and previous.get("vehicles"):
        records = [copy.deepcopy(r) for r in previous["vehicles"] if isinstance(r, dict)]
        previous_global = True
    else:
        records, baseline_manifest = adapt_existing()
        previous_global = False
        print(f"Loaded {len(records)} existing Milestone 2 records from baseline.")
    existing_release_names: set[str] = set()
    if args.existing_release_assets_file and Path(args.existing_release_assets_file).is_file():
        existing_release_names = {line.strip() for line in Path(args.existing_release_assets_file).read_text(encoding="utf-8").splitlines() if line.strip()}
    known = make_index()
    print(f"Known makes loaded: {len(known)}; existing records: {len(records)}; existing global release assets: {len(existing_release_names)}.")
    existing_sources = {(str(r.get("source_id")), str(r.get("source_candidate_id"))) for r in records}
    existing_downloads = {str(r.get("download_url")) for r in records if r.get("download_url")}
    existing_shas = {str(r.get("sha256")) for r in records if r.get("sha256")}
    existing_keys = {dedupe_key(r) for r in records}
    candidates: list[dict[str, Any]] = []
    source_meta: list[dict[str, Any]] = []
    pack1, meta1 = build_pack_candidates("ibnuyahya/sim-models-pack1", "main", "ibnuyahya-pack1", known)
    candidates.extend(pack1); source_meta.append(meta1)
    print("Pack1:", json.dumps(meta1, ensure_ascii=False)[:400])
    pack2, meta2 = build_pack_candidates("ibnuyahya/sim-models-pack2", "main", "ibnuyahya-pack2", known)
    candidates.extend(pack2); source_meta.append(meta2)
    print("Pack2:", json.dumps(meta2, ensure_ascii=False)[:400])
    candidates.append(auto_atlas_candidate(known))
    source_meta.append({"source_id": "ahnuchen-auto-atlas", "repo": "ahnuchen/auto-atlas", "candidates": 1,
                        "note": "Tesla Model 3 2018 with explicit CC BY 4.0 in src/data/models.ts; BMW M3 E30 duplicate and Chery license 'see model page' not acquired."})
    kay, meta_kay = kayquer_candidates(known)
    candidates.extend(kay); source_meta.append(meta_kay)
    print("Kayquer:", json.dumps(meta_kay, ensure_ascii=False)[:400])
    new_candidates = []
    skipped_existing = 0
    for cand in candidates:
        key = (str(cand.get("source_id")), str(cand.get("source_candidate_id")))
        if key in existing_sources or str(cand.get("download_url")) in existing_downloads:
            skipped_existing += 1
            continue
        new_candidates.append(cand)
    print(f"Candidates: {len(candidates)}; already present: {skipped_existing}; to acquire: {len(new_candidates)}.")
    rejections: list[dict[str, Any]] = []
    new_records: list[dict[str, Any]] = []
    if new_candidates:
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            futures = {pool.submit(process_global_candidate, cand, staging, args): cand for cand in new_candidates}
            for future in as_completed(futures):
                try:
                    res = future.result()
                except Exception as exc:  # noqa: BLE001
                    cand = futures[future]
                    res = {"ok": False, "rejection": {
                        "source_id": cand.get("source_id"), "source_candidate_id": cand.get("source_candidate_id"),
                        "source_name": cand.get("source_name"), "reason": f"worker error: {exc}",
                        "download_status": "error", "validation_status": "rejected",
                    }}
                if res.get("ok"):
                    new_records.append(res["record"])
                else:
                    rejections.append(res["rejection"])
    duplicates: list[dict[str, Any]] = []
    accepted_new: list[dict[str, Any]] = []
    seen_sha = set(existing_shas)
    seen_keys = set(existing_keys)
    for record in sorted(new_records, key=lambda r: (r.get("global_classification") != "COMPLETE_REAL_VEHICLE",
                                                     -int(r.get("triangle_count") or 0),
                                                     str(r.get("source_id")), str(r.get("source_candidate_id")))):
        sha = str(record.get("sha256") or "")
        key = dedupe_key(record)
        duplicate_of = None
        reason = None
        if sha in seen_sha:
            duplicate_of = "existing_or_canonical_sha256"
            reason = "same_sha256"
        elif key in seen_keys:
            duplicate_of = "existing_or_canonical_vehicle"
            reason = "same_vehicle_key"
        if duplicate_of:
            dup = {k: v for k, v in record.items() if not str(k).startswith("_")}
            dup["duplicate_of"] = duplicate_of
            dup["duplicate_reason"] = reason
            duplicates.append(dup)
            continue
        seen_sha.add(sha)
        seen_keys.add(key)
        accepted_new.append(record)
    all_records = records + accepted_new
    # Unique filenames / asset names across the merged collection.
    used_names = {str(r.get("filename")) for r in records if r.get("filename")}
    for record in accepted_new:
        filename = str(record.get("_filename") or record.get("filename") or "")
        if filename in used_names:
            stem = Path(filename).stem
            filename = f"{stem}_{str(record.get('sha256') or '').upper()[:8]}.glb"
        used_names.add(filename)
        record["filename"] = filename
        record["release_asset_name"] = filename
        record["release_tag"] = args.release_tag
        record["storage"] = "github_release"
        record["local_path"] = None
        record["repository_path"] = None
        folder = record.get("category_folder") or "PASSENGER_CARS"
        record["expected_local_path"] = (Path("GLOBAL_VEHICLE_ASSETS") / folder / base.slug(record.get("brand")) /
                                          base.slug(record.get("model")) / filename).as_posix()
        record["asset_url"] = RELEASE_PREFIX + urllib.parse.quote(args.release_tag) + "/" + urllib.parse.quote(filename)
    # Ensure previous records still have required global fields and keep existing URLs.
    for record in records:
        record.setdefault("global_classification", "COMPLETE_REAL_VEHICLE" if record.get("classification") == "A_complete" else ("PARTIAL_REAL_VEHICLE" if record.get("classification") == "B_partial" else record.get("classification")))
        record.setdefault("classifications", [record.get("global_classification")])
        record.setdefault("availability_groups", availability_groups(
            record.get("licence"), record.get("commercial_use_allowed"),
            record.get("attribution_required"), "SA" in str(record.get("licence") or "")))
        record.setdefault("share_alike_required", "SA" in str(record.get("licence") or ""))
        record.setdefault("release_tag", "real-vehicle-glb-v1")
    # Repair a missing global Release asset for a reused global record.
    repaired: list[str] = []
    for record in all_records:
        if record.get("release_tag") != args.release_tag:
            continue
        asset_name = str(record.get("release_asset_name") or record.get("filename") or "")
        if not asset_name or asset_name in existing_release_names:
            continue
        if record.get("_staging_glb") and Path(str(record["_staging_glb"])).is_file():
            continue
        if record.get("local_path") and (ROOT / str(record["local_path"])).is_file():
            continue
        url = str(record.get("download_url") or "")
        expected_sha = str(record.get("sha256") or "")
        if not url:
            continue
        data, error = base.request_bytes(url, max_bytes=args.max_file_bytes, timeout=90, retries=3)
        if error is None and data is not None and base.sha256_bytes(data) == expected_sha:
            path = staging / ("repair_" + (base.lower_slug(record.get("vehicle_id")) or "asset") + ".glb")
            path.write_bytes(data)
            record["_staging_glb"] = str(path)
            repaired.append(asset_name)
        else:
            print(f"WARNING: missing global Release asset could not be repaired: {asset_name}: {error}")
    uploads = []
    release_manifest = []
    for record in all_records:
        if record.get("release_tag") != args.release_tag:
            continue
        name = str(record.get("release_asset_name") or record.get("filename") or "")
        if not name:
            continue
        release_manifest.append({"asset_name": name, "vehicle_id": record.get("vehicle_id"),
                                 "sha256": record.get("sha256"), "size_bytes": record.get("size_bytes"),
                                 "asset_url": record.get("asset_url"), "source_id": record.get("source_id")})
        if name in existing_release_names:
            continue
        path = None
        if record.get("_staging_glb") and Path(str(record["_staging_glb"])).is_file():
            path = str(Path(str(record["_staging_glb"])).resolve())
        elif record.get("local_path") and (ROOT / str(record["local_path"])).is_file():
            path = str((ROOT / str(record["local_path"])).resolve())
        if path:
            uploads.append({"asset_name": name, "path": path, "sha256": record.get("sha256"),
                            "vehicle_id": record.get("vehicle_id"), "source_id": record.get("source_id")})
    write_json(REPORTS / "global_release_upload_files.json", {"uploads": uploads, "count": len(uploads), "repaired_asset_names": repaired})
    write_json(REPORTS / "global_release_asset_manifest.json", {"schema_version": "1.0",
                                                               "generated_on": now_iso(), "release_tag": args.release_tag,
                                                               "count": len(release_manifest), "assets": release_manifest})
    # Counts
    real_records = [r for r in all_records if r.get("real_production_vehicle") is True]
    complete = [r for r in real_records if r.get("global_classification") == "COMPLETE_REAL_VEHICLE"]
    partial = [r for r in real_records if r.get("global_classification") == "PARTIAL_REAL_VEHICLE"]
    generic = [r for r in all_records if r.get("global_classification") == "GENERIC_VEHICLE"]
    concept = [r for r in all_records if r.get("global_classification") == "CONCEPT_VEHICLE"]
    by_classification: dict[str, int] = {}
    for r in all_records:
        key = str(r.get("global_classification") or "unknown")
        by_classification[key] = by_classification.get(key, 0) + 1
    by_license: dict[str, int] = {}
    by_availability: dict[str, int] = {}
    by_brand: dict[str, int] = {}
    by_country: dict[str, int] = {}
    by_category: dict[str, int] = {}
    by_year: dict[str, int] = {}
    by_generation: dict[str, int] = {}
    for r in all_records:
        lic = str(r.get("licence") or "unknown")
        by_license[lic] = by_license.get(lic, 0) + 1
        for group in r.get("availability_groups", []):
            by_availability[group] = by_availability.get(group, 0) + 1
        if r.get("real_production_vehicle") is True:
            brand = str(r.get("brand") or "unknown")
            by_brand[brand] = by_brand.get(brand, 0) + 1
            country = str(r.get("country") or "unknown")
            by_country[country] = by_country.get(country, 0) + 1
            by_category[str(r.get("vehicle_category") or "unknown")] = by_category.get(str(r.get("vehicle_category") or "unknown"), 0) + 1
        if r.get("year") is not None:
            by_year[str(r.get("year"))] = by_year.get(str(r.get("year")), 0) + 1
        if r.get("generation"):
            by_generation[str(r.get("generation"))] = by_generation.get(str(r.get("generation")), 0) + 1
    catalog, catalog_meta = build_catalog(known)
    covered, missing = match_catalog_to_assets(catalog, all_records)
    sources_report = {"skip": True} if args.skip_source_discovery else discover_sources()
    sources_report["candidate_notes"] = [
        {"repo": "jeanpx/glb-cars", "status": "candidate_not_acquired", "reason": "4 real-brand GLBs (Audi Q7, Lamborghini Gallardo, Chevrolet Corvette ZR1 x2) but repository states no licence."},
        {"repo": "harmasctl/3dmodel-car", "status": "candidate_not_acquired", "reason": "BMW 1M and BMW M4 F82 GLBs, but no licence file or README licence statement."},
        {"repo": "moizahmad418/aventador-3d-configurator", "status": "candidate_not_acquired", "reason": "MIT repository licence, but README says model files came from tf3dm.com; per-model asset licence not established."},
        {"repo": "sebastianvasquezechavarria1234/car-showcase-3d-three.js", "status": "candidate_not_acquired", "reason": "Ford Mustang GT3-77 GLB; no licence stated."},
        {"repo": "Touhid-HZ/shooter-asset-library", "status": "candidate_not_acquired_bulk", "reason": "CC0 library with 480 generic low-poly vehicles; kept separate from real production vehicles and not bulk-downloaded in this run."},
    ]
    source_models: dict[str, int] = {}
    for r in all_records:
        sid = str(r.get("source_id") or "unknown")
        source_models[sid] = source_models.get(sid, 0) + 1
    src_entries = [
        {"source_id": "cadusr-obd-car-models", "url": "https://github.com/cadusr/obd-car-models",
         "acquisition_used": True, "license_evidence": "Per-model CC licences in catalog.json; README states third-party CC BY / CC BY-SA / CC0 / CC BY-NC / CC BY-NC-SA.",
         "acquired_models": source_models.get("cadusr-obd-car-models", 0)},
        {"source_id": "ibnuyahya-pack1", "url": "https://github.com/ibnuyahya/sim-models-pack1",
         "acquisition_used": True, "license_evidence": "CREDITS.md gives each model's own CC licence, creator and Sketchfab source; README lists Indonesian vehicles.",
         "acquired_models": source_models.get("ibnuyahya-pack1", 0)},
        {"source_id": "ibnuyahya-pack2", "url": "https://github.com/ibnuyahya/sim-models-pack2",
         "acquisition_used": True, "license_evidence": "CREDITS.md gives each model's own CC/MIT/ Apache licence, creator and Sketchfab source; README lists OpenX/global vehicles.",
         "acquired_models": source_models.get("ibnuyahya-pack2", 0)},
        {"source_id": "ahnuchen-auto-atlas", "url": "https://github.com/ahnuchen/auto-atlas",
         "acquisition_used": True, "license_evidence": "src/data/models.ts declares Tesla Model 3 2018 CC BY 4.0 with Sketchfab source; BMW duplicate/Chery unverified licence not acquired.",
         "acquired_models": source_models.get("ahnuchen-auto-atlas", 0)},
        {"source_id": "kayquer-rally-cars", "url": "https://github.com/kayquer/rally-cars-low-poly-3d-models",
         "acquisition_used": True, "license_evidence": "README/LICENSE state CC0 1.0 and explicitly say all cars/brands/names are fictional; classified CONCEPT_VEHICLE.",
         "acquired_models": source_models.get("kayquer-rally-cars", 0)},
    ]
    verified_bytes = sum(int(r.get("size_bytes") or 0) for r in all_records)
    cumulative_new = sum(1 for r in all_records if r.get("release_tag") == args.release_tag)
    counts = {
        "total_records": len(all_records),
        "preserved_existing_records": sum(1 for r in records if r.get("asset_origin") == "existing_milestone_2" or r.get("source_id") == "cadusr-obd-car-models"),
        "new_acquired_records": cumulative_new,
        "new_acquired_this_run": len(accepted_new),
        "total_real_vehicle_models": len(real_records),
        "complete_real_vehicle_models": len(complete),
        "partial_real_vehicle_models": len(partial),
        "generic_vehicle_models": len(generic),
        "concept_vehicle_models": len(concept),
        "unique_manufacturers": len({base.norm_text(r.get("brand")) for r in real_records if r.get("brand")}),
        "unique_generations": len({r.get("generation") for r in all_records if r.get("generation")}),
        "unique_model_years": len({r.get("year") for r in all_records if r.get("year") is not None}),
        "commercially_usable_assets": sum(1 for r in all_records if r.get("commercial_use_allowed") is True),
        "non_commercial_assets": sum(1 for r in all_records if r.get("commercial_use_allowed") is False),
        "missing_vehicles": len(missing),
        "catalog_vehicles": len(catalog),
        "failed_downloads": sum(1 for r in rejections if r.get("download_status") == "download_failed"),
        "broken_asset_urls": 0,
        "verified_glb_bytes": verified_bytes,
        "verified_glb_bytes_mb": round(verified_bytes / 1048576, 2),
        "valid_glb_files": len(all_records),
        "low_poly_real_vehicles": sum(1 for r in real_records if "LOW_POLY_REAL_VEHICLE" in r.get("classifications", [])),
        "game_ready_vehicles": sum(1 for r in all_records if "GAME_READY_VEHICLE" in r.get("classifications", [])),
    }
    manifest = {
        "schema_version": "1.0", "generated_by": "07_TOOLS_AND_CONVERSION/Real_Vehicles/acquire_global_vehicles.py",
        "generated_on": now_iso(), "evidence_date": EVIDENCE_DATE,
        "title": "Global Vehicle GLB Acquisition — expansion milestone",
        "counts": counts, "by_brand": dict(sorted(by_brand.items())),
        "by_country": dict(sorted(by_country.items())), "by_category": dict(sorted(by_category.items())),
        "by_classification": dict(sorted(by_classification.items())),
        "by_license": dict(sorted(by_license.items())),
        "by_availability_group": dict(sorted(by_availability.items())),
        "by_year": dict(sorted(by_year.items())), "by_generation": dict(sorted(by_generation.items())),
        "sources": src_entries, "source_discovery": sources_report,
        "source_meta": source_meta,
        "vehicles": [{k: v for k, v in r.items() if not str(k).startswith("_")} for r in all_records],
        "rejected": rejections, "duplicates": duplicates,
        "catalog": {"entries": len(catalog), "covered": len(covered), "missing": len(missing), **catalog_meta},
        "release_tag": args.release_tag,
        "deliverables": {
            "global_manifest": "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_manifest.json",
            "global_index": "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_index.json",
            "global_catalog": "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_catalog.json",
            "global_missing": "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_missing.json",
            "global_sources": "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_asset_sources.json",
            "coverage_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_VEHICLE_COVERAGE_REPORT.md",
            "missing_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_VEHICLE_MISSING_MODELS.md",
            "source_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_ASSET_SOURCE_REPORT.md",
            "quality_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_GLB_QUALITY_REPORT.md",
            "license_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_LICENSE_REPORT.md",
            "acquisition_report": "GLOBAL_VEHICLE_ASSETS/REPORTS/GLOBAL_ACQUISITION_REPORT.md",
        },
        "phase_complete": False,
        "milestone_status": "global_expansion_pending_ci_validation",
        "ci_status": "pending",
    }
    build_reports(manifest, all_records, catalog, missing, sources_report, catalog_meta, rejections, duplicates)
    global_index = build_global_index(all_records)
    write_json(MANIFESTS / "global_vehicle_index.json", global_index)
    write_json(REPORTS / "global_vehicle_index.json", global_index)
    print("Global acquisition summary:")
    print(json.dumps(counts, indent=2))
    print(f"Global release upload list: {len(uploads)} file(s); missing repair attempts: {len(repaired)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
