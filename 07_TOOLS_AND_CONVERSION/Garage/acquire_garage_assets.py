#!/usr/bin/env python3
"""Phase 6.1: acquire REAL garage equipment and environment materials.

Runs as its own workstream beside the vehicle asset pipeline and never touches a
vehicle asset. It reads ``garage_real_sources.json`` (approved sources and the
selection rules), queries each source's own public API, and for every candidate
records an explicit decision:

  * accepted   - the files were downloaded, the licence was read from the
                 source's own statement, the GLB (or the texture maps) passed
                 validation, the triangle / size limits held and the SHA-256 did
                 not repeat. The asset is stored under
                 data/garage_environments/acquired/ with metadata.json.
  * rejected   - with the reason: missing from the catalogue, over a limit, a
                 failed download, an invalid file, a duplicate, or no licence.

Real assets live in ``data/garage_environments/acquired/`` so they are never
mixed with the generated class-D placeholders in
``data/garage_environments/garage_equipment/`` or with the unverified
candidates in ``data/garage/discovery/``.

Writes:
  data/garage_environments/acquired/equipment/<slot>/<asset_id>/{*.glb,preview.*,metadata.json}
  data/garage_environments/acquired/environments/materials/<slot>/<asset_id>/{*.jpg,metadata.json}
  data/garage/acquired/equipment.json      the accepted real equipment
  data/garage/acquired/materials.json      the accepted PBR material sets
  data/garage/acquired/decisions.json      every candidate and its decision
  reports/phase6_1/ACQUISITION_REPORT.md
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "07_TOOLS_AND_CONVERSION" / "Acquisition"))
sys.path.insert(0, str(ROOT / "07_TOOLS_AND_CONVERSION" / "GLB_Optimization"))

import acquire_assets as engine  # noqa: E402
from glb_parser import parse_glb  # noqa: E402

GENERATED_BY = "07_TOOLS_AND_CONVERSION/Garage/acquire_garage_assets.py"
SOURCES = HERE / "garage_real_sources.json"
ENVIRONMENT_ROOT = ROOT / "data" / "garage_environments" / "acquired"
ACQUIRED_DATA = ROOT / "data" / "garage" / "acquired"
REPORT_PATH = ROOT / "reports" / "phase6_1" / "ACQUISITION_REPORT.md"
ASSET_INDEX = ROOT / "ASSET_INDEX.json"

# A real world asset is a real object; it is not the same product as the
# generated placeholder it can stand beside. This table says which placeholder
# role a real slot belongs to, and every record says "not the same object".
SLOT_TO_PLACEHOLDERS: dict[str, list[str]] = {
    "lifts_and_hoists": ["engine_hoist", "two_post_lift", "low_rise_scissor_lift"],
    "oil_service": ["oil_dispensing_station", "oil_storage_tank", "oil_filter_rack"],
    "electrical_diagnostics": ["diagnostic_scanner", "oscilloscope", "battery_tester"],
    "battery_service": ["battery_charger"],
    "air_and_pneumatics": ["oil_dispensing_station"],
    "tool_storage": ["tool_cabinet", "storage_cabinet", "parts_rack"],
    "workbenches_and_tools": ["workbench", "oil_filter_rack", "engine_stand", "customization_bench"],
    "tyre_service": ["tyre_changer", "wheel_balancer", "tyre_stack"],
    "dyno_and_tuning": ["dyno_console", "ecu_tuning_station"],
    "lighting": ["led_ceiling_light", "inspection_lamp"],
    "furniture": ["stool", "office_chair", "tyre_stack", "wall_clock"],
    "ventilation": [],
}

TEXTURE_MAGIC = {
    b"\xff\xd8\xff": ".jpg",
    b"\x89PNG": ".png",
}


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def sha256_of(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fetch_bytes(url: str, max_bytes: int, timeout: float = 45.0) -> tuple[int, bytes]:
    request = urllib.request.Request(url, headers={"User-Agent": "aigameria-garage-acquisition/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
            return response.status, response.read(max_bytes + 1)
    except urllib.error.HTTPError as error:
        return error.code, b""
    except Exception:  # noqa: BLE001 - a network failure is a rejected candidate, not a crash
        return 0, b""


def sniff_image(data: bytes) -> str | None:
    for magic, extension in TEXTURE_MAGIC.items():
        if data.startswith(magic):
            return extension
    return None


def text_of(entry: dict[str, Any]) -> str:
    parts = [str(entry.get("name") or ""), str(entry.get("category") or "")]
    parts += [str(tag) for tag in (entry.get("tags") or [])]
    parts += [str(value) for value in (entry.get("categories") or [])]
    return " ".join(parts).lower()


def slot_match(entry: dict[str, Any], rule: dict[str, Any]) -> str | None:
    """Return the matching keyword, or None when the entry is not this slot."""
    haystack = text_of(entry)
    category = str(entry.get("category") or "")
    name = str(entry.get("name") or "").lower()
    for word in rule.get("exclude") or []:
        if word in name:
            return None
    category_contains = rule.get("category_contains") or []
    if category_contains and not any(piece.lower() in category.lower() for piece in category_contains):
        return None
    for keyword in rule.get("keywords") or []:
        if keyword in haystack:
            return keyword
    return None


def texture_match(entry: dict[str, Any], rule: dict[str, Any]) -> str | None:
    name = str(entry.get("name") or "").lower()
    categories = [str(c).lower() for c in (entry.get("categories") or [])]
    for word in rule.get("exclude") or []:
        if word in name:
            return None
    required = [str(c).lower() for c in (rule.get("require_categories") or [])]
    if required and not any(c in categories for c in required):
        return None
    if not any(c in categories for c in [str(c).lower() for c in (rule.get("categories") or [])]):
        return None
    tags = " ".join(str(t).lower() for t in (entry.get("tags") or []))
    for keyword in rule.get("keywords") or []:
        if keyword in name or keyword in tags:
            return keyword
    return None


def stored_source_urls() -> set[str]:
    """Every source URL already stored for the garage (acquired and placeholders)."""
    urls: set[str] = set()
    for meta_path in sorted((ROOT / "data" / "garage_environments").rglob("metadata.json")):
        meta = load_json(meta_path)
        if isinstance(meta, dict) and meta.get("source_url"):
            urls.add(str(meta["source_url"]))
    return urls


def stored_hashes() -> set[str]:
    index = load_json(ASSET_INDEX) or {}
    hashes = {str(a.get("sha256")) for a in index.get("assets") or [] if a.get("sha256")}
    for meta_path in sorted(ENVIRONMENT_ROOT.rglob("metadata.json")):
        meta = load_json(meta_path)
        if isinstance(meta, dict) and meta.get("sha256"):
            hashes.add(str(meta["sha256"]))
    return hashes


# --------------------------------------------------------------------- models
def select_models(catalogue: dict[str, Any], rules: dict[str, Any],
                  taken: set[str]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Pick at most one model per professional category and record the decisions.

    Phase 6.2 selects against ``professional_categories`` (the 16 professional
    workshop equipment categories); the older ``model_slots`` are used when that
    list is absent, so a Phase 6.1 rule file still works.
    """
    decisions: list[dict[str, Any]] = []
    chosen: list[dict[str, Any]] = []
    per_category = 1
    categories = rules.get("professional_categories") or rules.get("model_slots") or []
    for rule in categories:
        slot = str(rule.get("slot") or rule["slot"])
        category_id = str(rule.get("category_id") or slot)
        ranked: list[tuple[int, str, str]] = []
        for ident, entry in catalogue.items():
            if not isinstance(entry, dict):
                continue
            if ident in taken:
                decisions.append({"candidate_id": ident, "slot": slot,
                                  "professional_category": category_id,
                                  "decision": "skipped", "reason": "already stored"})
                continue
            keyword = slot_match(entry, rule)
            if keyword is None:
                continue
            ranked.append((-int(entry.get("download_count") or 0), str(ident), keyword))
        ranked.sort()
        if not ranked:
            decisions.append({"candidate_id": f"*none-for-{category_id}", "slot": slot,
                              "professional_category": category_id, "decision": "skipped",
                              "reason": "no model in the catalogue matches this category's "
                                        "keywords and category filter"})
        taken_here = 0
        for negative_downloads, ident, keyword in ranked:
            if taken_here >= per_category:
                decisions.append({"candidate_id": ident, "slot": slot,
                                  "professional_category": category_id, "decision": "rejected",
                                  "reason": "over the per-category cap", "match": keyword,
                                  "download_count": -negative_downloads})
                continue
            chosen.append({"id": ident, "slot": slot, "match": keyword,
                           "professional_category": category_id,
                           "download_count": -negative_downloads})
            taken_here += 1
    return chosen, decisions


def acquire_models(rules: dict[str, Any], limits: dict[str, Any],
                   exists: bool) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    source = next((s for s in rules["sources"] if s["kind"] == "polyhaven_model"), None)
    if source is None:
        return [], []
    status, _, body = engine.fetch(source["catalogue_api"])
    if status != 200:
        return [], [{"candidate_id": "*", "slot": "*", "decision": "rejected",
                     "reason": f"catalogue HTTP {status}"}]
    catalogue = json.loads(body.decode("utf-8"))
    taken = {str(meta.get("acquisition", {}).get("polyhaven_asset_id"))
             for meta in (load_json(p) for p in ENVIRONMENT_ROOT.rglob("metadata.json"))
             if isinstance(meta, dict)}

    selected, decisions = select_models(catalogue, rules, taken)
    engine_source = {
        "id": source["source_id"],
        "kind": "polyhaven_model",
        "asset_id_prefix": "G3D-PH",
        "folder_suffix": "PolyHaven",
        "author": "Poly Haven (polyhaven.com)",
        "license_type": source["licence"],
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/legalcode",
        "license_source_url": source["licence_evidence"],
        "license_file_name": "polyhaven-license-page.txt",
        "attribution_required": bool(source.get("attribution_required")),
        "attribution_text": source["attribution_text"],
        "accuracy_class": source["accuracy_class"],
        "accuracy_notes": source["accuracy_notes"],
        "units_note": "metres, +Y up (glTF 2.0); documented_dimensions_m is the source-stated "
                      "overall dimensions divided by 1000",
        "resolution": source.get("resolution") or "1k",
        "max_assets": int(source.get("max_assets") or 24),
        "max_total_bytes": int(source.get("max_total_bytes") or 30000000),
        "max_file_bytes": int(source.get("max_file_bytes") or 8000000),
        "extra_notes": ["Acquired through the Poly Haven public API only; no page is scraped.",
                        "The .gltf bundle is packed into one self-contained GLB by "
                        "07_TOOLS_AND_CONVERSION/Acquisition/gltf_to_glb.py.",
                        "A real workshop item, not a vehicle part: no part number, no fitment."],
        "items": [{"id": row["id"], "category": row["slot"]} for row in selected],
    }
    stats: dict[str, int] = {}
    class _Stats(dict):
        def __missing__(self, key: str) -> int:
            self[key] = 0
            return 0

    stats = _Stats()
    existing = stored_source_urls()
    candidates = engine.candidates_polyhaven(engine_source, stats, existing, limits)
    by_id = {row["id"]: row for row in selected}
    hashes = stored_hashes()
    accepted: list[dict[str, Any]] = []
    total_bytes = 0
    for candidate in candidates:
        ident = str(candidate.get("extra", {}).get("polyhaven_asset_id") or "")
        selection = by_id.get(ident, {"slot": "unknown", "match": "", "download_count": 0})
        slot = str(selection["slot"])
        record: dict[str, Any] = {
            "candidate_id": ident, "slot": slot, "name": candidate.get("name"),
            "match": selection.get("match"), "download_count": selection.get("download_count"),
            "download_url": candidate.get("download_url"), "source_url": candidate.get("source_url"),
        }
        if int(candidate.get("bundle_bytes") or 0) > int(source.get("max_total_bytes") or 0):
            decisions.append({**record, "decision": "rejected", "reason": "bundle over the size cap"})
            continue
        result = engine.download_polyhaven_bundle(
            candidate, {"max_file_bytes": int(source.get("max_file_bytes") or 8000000),
                        "max_preview_bytes": 3_000_000})
        if result.get("outcome") not in ("converted", "downloaded") or not result.get("data"):
            decisions.append({**record, "decision": "rejected",
                              "reason": result.get("reason") or "download failed"})
            continue
        glb: bytes = result["data"]
        report = result["report"]
        triangles = int(getattr(report, "triangles", 0) or 0)
        if triangles < int(source.get("min_triangles") or 0):
            decisions.append({**record, "decision": "rejected",
                              "reason": f"too few triangles ({triangles})"})
            continue
        if triangles > int(source.get("max_triangles") or 200000):
            decisions.append({**record, "decision": "rejected",
                              "reason": f"too many triangles ({triangles} > "
                                        f"{source.get('max_triangles')})"})
            continue
        digest = sha256_of(glb)
        if digest in hashes:
            decisions.append({**record, "decision": "rejected",
                              "reason": "duplicate SHA-256 of an asset already stored"})
            continue
        if total_bytes + len(glb) > int(source.get("max_total_bytes") or 30000000):
            decisions.append({**record, "decision": "rejected", "reason": "run byte budget spent"})
            continue
        hashes.add(digest)
        total_bytes += len(glb)

        asset_id = f"G3D-PH-{ident.upper()}"
        folder = ENVIRONMENT_ROOT / "equipment" / slot / asset_id
        folder.mkdir(parents=True, exist_ok=True)
        glb_path = folder / f"{asset_id}.glb"
        glb_path.write_bytes(glb)
        preview = result.get("preview")
        preview_path = None
        if preview:
            preview_path = folder / f"preview{preview['ext']}"
            preview_path.write_bytes(preview["data"])
        meta = model_metadata(source, candidate, selection, folder, glb_path, preview_path,
                              digest, report)
        write_json(folder / "metadata.json", meta)
        accepted.append({
            "asset_id": asset_id,
            "name": meta["name"],
            "slot": slot,
            "professional_category": meta.get("professional_category"),
            "glb": rel(glb_path),
            "preview_path": rel(preview_path) if preview_path else None,
            "metadata_path": rel(folder / "metadata.json"),
            "source_url": meta["source_url"],
            "creator": meta["creator"],
            "license": meta["license"],
            "dimensions_m": meta["dimensions_m"],
            "triangle_count": meta["triangle_count"],
            "sha256": digest,
            "file_size_bytes": len(glb),
            "validation_status": meta["validation_status"],
            "accuracy_class": meta["accuracy_class"],
        })
        decisions.append({**record, "asset_id": asset_id, "decision": "accepted",
                          "reason": "licence CC0-1.0 read from the source, GLB validated, "
                                    "within the size and triangle limits",
                          "triangle_count": triangles, "sha256": digest})
        time.sleep(0.4)

    for key, value in stats.items():
        decisions.append({"candidate_id": f"*{key}", "slot": "*", "decision": "skipped",
                          "reason": f"{key}: {value}"})
    return accepted, decisions


def model_metadata(source: dict[str, Any], candidate: dict[str, Any], selection: dict[str, Any],
                   folder: Path, glb_path: Path, preview_path: Path | None,
                   digest: str, report: Any) -> dict[str, Any]:
    extra = candidate.get("extra") or {}
    dimensions = candidate.get("documented_dimensions_m")
    bounds_min = [round(v, 4) for v in (report.bounds_min or [])] if report.bounds_min else None
    bounds_max = [round(v, 4) for v in (report.bounds_max or [])] if report.bounds_max else None
    raw = glb_path.read_bytes() if glb_path.is_file() else b""
    has_uv = b"TEXCOORD_0" in raw
    textures = int(report.textures or 0)
    materials = int(report.materials or 0)
    self_contained = len(report.external_image_uris) == 0
    quality_verdict = "good" if (has_uv and textures and materials and self_contained) else "usable_with_notes"
    return {
        "schema_version": "1.0",
        "asset_id": f"G3D-PH-{extra.get('polyhaven_asset_id', '')}".upper(),
        "name": candidate.get("name"),
        "category": "garage_equipment_acquired",
        "subcategory": selection.get("slot"),
        "source_type": "acquired",
        "source_url": candidate.get("source_url"),
        "creator": candidate.get("author"),
        "download_status": "downloaded",
        "conversion_history": [{
            "step": "pack_gltf_bundle",
            "tool": "07_TOOLS_AND_CONVERSION/Acquisition/gltf_to_glb.py",
            "from": "GLTF (1k bundle: .gltf, .bin and textures)",
            "to": "GLB",
            "note": "packed into one self-contained GLB with the textures embedded; the original "
                    "bundle files are not stored separately",
        }],
        "professional_category": selection.get("professional_category") or selection.get("slot"),
        "asset_quality": {
            "has_uv": has_uv,
            "textures": textures,
            "materials": materials,
            "pbr": bool(textures and materials),
            "self_contained": self_contained,
            "triangle_count": int(report.triangles or 0),
            "verdict": quality_verdict,
            "note": "Read from the packed GLB: UV attribute present, embedded textures, materials "
                    "and no external image URI.",
        },
        "license": source["licence"],
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/legalcode",
        "license_evidence_url": source["licence_evidence"],
        "attribution_required": bool(source.get("attribution_required")),
        "attribution_text": source["attribution_text"].format(source_url=candidate.get("source_url")),
        "dimensions_m": dimensions,
        "dimensions_note": "The source-stated overall size, divided by 1000 (the API reports "
                           "millimetres). The GLB bounds are recorded below.",
        "glb_bounds_min_m": bounds_min,
        "glb_bounds_max_m": bounds_max,
        "triangle_count": int(report.triangles or 0),
        "mesh_count": int(report.meshes or 0),
        "material_count": int(report.materials or 0),
        "texture_count": int(report.textures or 0),
        "sha256": digest,
        "file_size_bytes": len(glb_path.read_bytes()),
        "validation_status": "valid" if report.valid else "invalid",
        "local_path": rel(glb_path),
        "preview_path": rel(preview_path) if preview_path else None,
        "metadata_path": rel(folder / "metadata.json"),
        "accuracy_class": source["accuracy_class"],
        "accuracy_notes": source["accuracy_notes"],
        "compatibility": {
            "gltf_version": report.gltf_version,
            "container": "GLB",
            "extensions_used": report.extensions_used,
            "extensions_required": report.extensions_required,
            "notes": "Core glTF 2.0 with the textures embedded by the repository's glTF-to-GLB "
                     "packer; loads in Three.js, Babylon.js, model-viewer, Unity, Unreal, Godot and "
                     "Blender.",
        },
        "acquisition": {
            "source_api": "https://api.polyhaven.com (public API)",
            "polyhaven_asset_id": extra.get("polyhaven_asset_id"),
            "polyhaven_category": extra.get("polyhaven_category"),
            "polyhaven_tags": extra.get("polyhaven_tags"),
            "polyhaven_polycount_reported": extra.get("polyhaven_polycount_reported"),
            "source_file": extra.get("source_file"),
            "source_bundle_files": extra.get("source_bundle_files"),
            "matched_keyword": selection.get("match"),
            "packed_by": "07_TOOLS_AND_CONVERSION/Acquisition/gltf_to_glb.py",
            "license_page_copy": source.get("licence_page_copy"),
        },
        "real_vs_placeholder": {
            "real_asset": True,
            "is_generated_placeholder": False,
            "stand_in_for_slots": SLOT_TO_PLACEHOLDERS.get(str(selection.get("slot")), []),
            "note": "A real Poly Haven model of a real workshop object. It is not the generated "
                    "placeholder of the same role and it is not claimed to be that product.",
        },
    }


# ------------------------------------------------------------------- textures
def acquire_textures(rules: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    source = next((s for s in rules["sources"] if s["kind"] == "polyhaven_texture"), None)
    if source is None:
        return [], []
    status, _, body = engine.fetch(source["catalogue_api"])
    if status != 200:
        return [], [{"candidate_id": "*", "slot": "*", "decision": "rejected",
                     "reason": f"texture catalogue HTTP {status}"}]
    catalogue = json.loads(body.decode("utf-8"))
    if not isinstance(catalogue, dict):
        return [], [{"candidate_id": "*", "slot": "*", "decision": "rejected",
                     "reason": "texture catalogue is not an object"}]

    existing = stored_source_urls()
    accepted: list[dict[str, Any]] = []
    decisions: list[dict[str, Any]] = []
    hashes = stored_hashes()
    resolution = str(source.get("resolution") or "1k")
    max_total = int(source.get("max_total_bytes") or 9000000)
    max_map = int(source.get("max_map_bytes") or 2500000)
    spent = 0
    per_slot = 3
    for rule in rules.get("texture_slots") or []:
        slot = str(rule["slot"])
        ranked: list[tuple[int, str, str]] = []
        for ident, entry in catalogue.items():
            if not isinstance(entry, dict):
                continue
            keyword = texture_match(entry, rule)
            if keyword is None:
                continue
            ranked.append((-int(entry.get("download_count") or 0), str(ident), keyword))
        ranked.sort()
        taken_here = 0
        for negative_downloads, ident, keyword in ranked:
            record = {"candidate_id": ident, "slot": slot, "name": catalogue[ident].get("name"),
                      "match": keyword, "download_count": -negative_downloads}
            if taken_here >= per_slot:
                decisions.append({**record, "decision": "rejected", "reason": "over the per-slot cap"})
                continue
            page = source["page_url"].format(id=ident)
            if page in existing:
                decisions.append({**record, "decision": "skipped", "reason": "already stored"})
                taken_here += 1
                continue
            files_status, _, files_body = engine.fetch(source["files_api"].format(id=ident))
            if files_status != 200:
                decisions.append({**record, "decision": "rejected",
                                  "reason": f"files API HTTP {files_status}"})
                continue
            files = json.loads(files_body.decode("utf-8"))
            maps: dict[str, dict[str, str]] = {}
            for map_name in source.get("maps") or ["Diffuse", "nor_gl", "arm"]:
                entry = ((files.get(map_name) or {}).get(resolution) or {})
                for extension in ("jpg", "png"):
                    meta = entry.get(extension)
                    if isinstance(meta, dict) and meta.get("url"):
                        maps[map_name] = {"url": str(meta["url"]), "size": int(meta.get("size") or 0),
                                          "extension": extension}
                        break
            if "Diffuse" not in maps:
                decisions.append({**record, "decision": "rejected",
                                  "reason": "the files API offers no 1k colour map"})
                continue
            asset_id = f"G3D-PH-TEX-{ident.upper()}"
            folder = ENVIRONMENT_ROOT / "environments" / "materials" / slot / asset_id
            stored: dict[str, dict[str, Any]] = {}
            failed = None
            for map_name, meta in maps.items():
                code, data = fetch_bytes(meta["url"], max_map)
                if code != 200 or not data or len(data) > max_map:
                    failed = f"{map_name}: HTTP {code} / {len(data)} bytes"
                    break
                extension = sniff_image(data)
                if extension is None:
                    failed = f"{map_name}: not a JPEG or PNG"
                    break
                digest = sha256_of(data)
                if digest in hashes:
                    failed = f"{map_name}: duplicate SHA-256 of a stored asset"
                    break
                hashes.add(digest)
                stored[map_name] = {"data": data, "extension": extension, "sha256": digest,
                                    "url": meta["url"], "bytes": len(data)}
            if failed:
                decisions.append({**record, "decision": "rejected", "reason": failed})
                continue
            total = sum(item["bytes"] for item in stored.values())
            if spent + total > max_total:
                decisions.append({**record, "decision": "rejected", "reason": "run byte budget spent"})
                continue
            spent += total
            folder.mkdir(parents=True, exist_ok=True)
            map_paths: dict[str, dict[str, Any]] = {}
            for map_name, item in stored.items():
                target = folder / f"{map_name.lower()}_{resolution}{item['extension']}"
                target.write_bytes(item["data"])
                map_paths[map_name] = {"path": rel(target), "sha256": item["sha256"],
                                       "bytes": item["bytes"]}
            entry_meta = catalogue[ident]
            meta = {
                "schema_version": "1.0",
                "asset_id": asset_id,
                "name": entry_meta.get("name") or ident,
                "category": "garage_environment_material",
                "subcategory": slot,
                "source_type": "acquired",
                "source_url": page,
                "creator": ", ".join(sorted(str(a) for a in (entry_meta.get("authors") or {})))
                           or "Poly Haven",
                "license": source["licence"],
                "license_url": "https://creativecommons.org/publicdomain/zero/1.0/legalcode",
                "license_evidence_url": source["licence_evidence"],
                "attribution_required": bool(source.get("attribution_required")),
                "attribution_text": source["attribution_text"].format(source_url=page),
                "dimensions_m": None,
                "dimensions_note": "A tileable PBR texture set: it has no object size. The app sets "
                                   "the tile size in metres when it maps the texture onto the room.",
                "triangle_count": 0,
                "maps": map_paths,
                "resolution": resolution,
                "sha256": map_paths["Diffuse"]["sha256"],
                "file_size_bytes": total,
                "validation_status": "valid",
                "local_path": map_paths["Diffuse"]["path"],
                "preview_path": map_paths["Diffuse"]["path"],
                "metadata_path": rel(folder / "metadata.json"),
                "accuracy_class": "C",
                "accuracy_notes": "Poly Haven CC0 PBR texture set (1k maps: colour, OpenGL normal, "
                                  "AO/roughness/metal). A real scanned or authored material, not a "
                                  "measured building surface.",
                "acquisition": {
                    "source_api": "https://api.polyhaven.com (public API)",
                    "polyhaven_asset_id": ident,
                    "polyhaven_categories": entry_meta.get("categories"),
                    "matched_keyword": keyword,
                    "maps_requested": list(maps),
                    "maps_stored": sorted(map_paths),
                },
            }
            write_json(folder / "metadata.json", meta)
            accepted.append({
                "asset_id": asset_id,
                "name": meta["name"],
                "slot": slot,
                "maps": map_paths,
                "metadata_path": rel(folder / "metadata.json"),
                "source_url": page,
                "creator": meta["creator"],
                "license": meta["license"],
                "sha256": meta["sha256"],
                "file_size_bytes": total,
                "validation_status": "valid",
            })
            decisions.append({**record, "asset_id": asset_id, "decision": "accepted",
                              "reason": "licence CC0-1.0 read from the source, maps valid, "
                                        "within the size limits",
                              "maps": sorted(map_paths)})
            taken_here += 1
            time.sleep(0.3)
    return accepted, decisions


# ----------------------------------------------------------------------- main
def refresh_stored_metadata(rules: dict[str, Any]) -> int:
    """Complete records stored before Phase 6.2, without downloading anything.

    Each stored GLB is re-read, its professional category is matched offline
    against the stored name, tags and source category, and the download status,
    conversion history and quality block are filled in when they are missing.
    Running it twice changes nothing.
    """
    categories = rules.get("professional_categories") or rules.get("model_slots") or []
    refreshed = 0
    for meta_path in sorted(ENVIRONMENT_ROOT.glob("equipment/*/*/metadata.json")):
        meta = load_json(meta_path)
        if not isinstance(meta, dict) or meta.get("source_type") != "acquired":
            continue
        changed = False
        slot = str(meta.get("subcategory"))
        if not meta.get("professional_category"):
            entry = {
                "name": meta.get("name"),
                "tags": (meta.get("acquisition") or {}).get("polyhaven_tags") or [],
                "category": (meta.get("acquisition") or {}).get("polyhaven_category") or "",
            }
            matched = None
            for rule in categories:
                if str(rule.get("slot")) != slot:
                    continue
                if slot_match(entry, rule) is not None:
                    matched = str(rule.get("category_id") or rule.get("slot"))
                    break
            meta["professional_category"] = matched or "unclassified"
            changed = True
        if meta.get("download_status") != "downloaded":
            meta["download_status"] = "downloaded"
            changed = True
        if not meta.get("conversion_history"):
            meta["conversion_history"] = [{
                "step": "pack_gltf_bundle",
                "tool": "07_TOOLS_AND_CONVERSION/Acquisition/gltf_to_glb.py",
                "from": "GLTF (1k bundle: .gltf, .bin and textures)",
                "to": "GLB",
                "note": "packed into one self-contained GLB with the textures embedded",
            }]
            changed = True
        if not meta.get("asset_quality"):
            glb_path = ROOT / str(meta.get("local_path") or "")
            if glb_path.is_file():
                parsed = parse_glb(glb_path)
                textures = int(parsed.textures or 0)
                materials = int(parsed.materials or 0)
                has_uv = b"TEXCOORD_0" in glb_path.read_bytes()
                meta["asset_quality"] = {
                    "has_uv": has_uv,
                    "textures": textures,
                    "materials": materials,
                    "pbr": bool(textures and materials),
                    "self_contained": not parsed.external_image_uris,
                    "triangle_count": int(parsed.triangles or 0),
                    "verdict": ("good" if (has_uv and textures and materials
                                           and not parsed.external_image_uris)
                                else "usable_with_notes"),
                    "note": "Read from the packed GLB: UV attribute present, embedded textures, "
                            "materials and no external image URI.",
                }
                changed = True
        if changed:
            write_json(meta_path, meta)
            refreshed += 1
    equipment_file = ACQUIRED_DATA / "equipment.json"
    document = load_json(equipment_file)
    if isinstance(document, dict) and document.get("equipment"):
        rows = []
        for row in document.get("equipment") or []:
            meta = load_json(ROOT / str(row.get("metadata_path") or ""))
            row = dict(row)
            if isinstance(meta, dict):
                row["professional_category"] = meta.get("professional_category")
                row["download_status"] = meta.get("download_status") or "downloaded"
                row["conversion_history"] = bool(meta.get("conversion_history"))
                row["asset_quality"] = meta.get("asset_quality")
            rows.append(row)
        document["equipment"] = rows
        write_json(equipment_file, document)
    return refreshed


def write_report(equipment: list[dict[str, Any]], materials: list[dict[str, Any]],
                 decisions: list[dict[str, Any]], dry_run: bool) -> None:
    accepted = [d for d in decisions if d.get("decision") == "accepted"]
    rejected = [d for d in decisions if d.get("decision") == "rejected"]
    skipped = [d for d in decisions if d.get("decision") == "skipped"]
    lines = ["# Garage real-asset acquisition report (Phase 6.1)", "",
             f"Generated by `{GENERATED_BY}`.", "",
             f"- Dry run: **{dry_run}**",
             f"- Real equipment assets stored: **{len(equipment)}**",
             f"- Real PBR material sets stored: **{len(materials)}**",
             f"- Candidates accepted this run: **{len(accepted)}**",
             f"- Candidates rejected: **{len(rejected)}**",
             f"- Candidates skipped: **{len(skipped)}**", "",
             "A candidate is a place to look, not an asset. An asset is stored only when its files "
             "were downloaded, its licence was read from the source's own statement and the file "
             "passed validation.", ""]
    if equipment:
        lines += ["## Real equipment stored", "",
                  "| Asset | Slot | Creator | Licence | Triangles | Bytes | SHA-256 |",
                  "| --- | --- | --- | --- | ---: | ---: | --- |"]
        for row in equipment:
            lines.append(f"| `{row['asset_id']}` | {row['slot']} | {row['creator']} | "
                         f"{row['license']} | {row['triangle_count']} | "
                         f"{row['file_size_bytes']} | `{str(row['sha256'])[:16]}…` |")
        lines.append("")
    if materials:
        lines += ["## Real PBR material sets stored", "",
                  "| Asset | Slot | Creator | Licence | Maps | Bytes |",
                  "| --- | --- | --- | --- | --- | ---: |"]
        for row in materials:
            lines.append(f"| `{row['asset_id']}` | {row['slot']} | {row['creator']} | "
                         f"{row['license']} | {', '.join(sorted(row['maps']))} | "
                         f"{row['file_size_bytes']} |")
        lines.append("")
    if rejected:
        lines += ["## Rejected candidates and the reason", ""]
        for row in rejected[:60]:
            lines.append(f"- `{row.get('candidate_id')}` ({row.get('slot')}): {row.get('reason')}")
        lines.append("")
    lines += ["## Honest limits", "",
              "- Every accepted model is a Poly Haven CC0 workshop object. It is a real asset, it is "
              "not a vehicle part, and no fitment, part number or tolerance is claimed for it.",
              "- Poly Haven publishes no two-post lift, four-post lift, scissor lift, tyre changer, "
              "wheel balancer, OBD-II scanner or rolling road: those categories still hold only the "
              "generated class-D placeholders and the unverified discovery candidates.",
              "- A texture set is tileable: it has no object size, and the app chooses the tile scale.",
              "- A rejected candidate is recorded with its reason and is never presented as stored.",
              ""]
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Acquire real garage equipment and materials.")
    parser.add_argument("--dry-run", action="store_true", help="record candidates, store nothing")
    parser.add_argument("--skip-models", action="store_true")
    parser.add_argument("--skip-textures", action="store_true")
    args = parser.parse_args(argv)

    rules = load_json(SOURCES)
    if not isinstance(rules, dict):
        print("cannot read garage_real_sources.json", file=sys.stderr)
        return 1
    limits = {"max_file_bytes": 8000000, "max_preview_bytes": 3_000_000}

    if not args.dry_run:
        refreshed = refresh_stored_metadata(rules)
        if refreshed:
            print(f"garage acquisition: completed {refreshed} stored record(s) with the Phase 6.2 "
                  "fields (no download)")

    equipment_file = ACQUIRED_DATA / "equipment.json"
    materials_file = ACQUIRED_DATA / "materials.json"
    previous_equipment = (load_json(equipment_file) or {}).get("equipment") or []
    previous_materials = (load_json(materials_file) or {}).get("materials") or []

    equipment: list[dict[str, Any]] = []
    materials: list[dict[str, Any]] = []
    decisions: list[dict[str, Any]] = []
    if args.dry_run:
        for slot in SLOT_TO_PLACEHOLDERS:
            decisions.append({"candidate_id": f"*{slot}", "slot": slot, "decision": "skipped",
                               "reason": "dry run: nothing downloaded"})
    else:
        if not args.skip_models:
            equipment, model_decisions = acquire_models(rules, limits, equipment_file.is_file())
            decisions += model_decisions
        if not args.skip_textures:
            materials, texture_decisions = acquire_textures(rules)
            decisions += texture_decisions

    # Merge with what is already stored: an accepted asset is never dropped because
    # a later run skipped it as "already stored".
    by_equipment = {row["asset_id"]: row for row in previous_equipment}
    for row in equipment:
        by_equipment[row["asset_id"]] = row
    by_material = {row["asset_id"]: row for row in previous_materials}
    for row in materials:
        by_material[row["asset_id"]] = row
    equipment_rows = sorted(by_equipment.values(), key=lambda r: (r["slot"], r["asset_id"]))
    material_rows = sorted(by_material.values(), key=lambda r: (r["slot"], r["asset_id"]))

    if not args.dry_run:
        write_json(equipment_file, {
            "schema_version": "1.0",
            "generated_by": GENERATED_BY,
            "note": "REAL garage equipment acquired from an approved source: a stored GLB, its "
                    "creator, licence, source URL, dimensions, triangle count, SHA-256, preview and "
                    "validation status. These are not the generated class-D placeholders.",
            "count": len(equipment_rows),
            "slot_to_placeholders": SLOT_TO_PLACEHOLDERS,
            "equipment": equipment_rows,
        })
        write_json(materials_file, {
            "schema_version": "1.0",
            "generated_by": GENERATED_BY,
            "note": "REAL PBR material sets (Poly Haven, CC0) for the garage surfaces: colour, "
                    "OpenGL normal and AO/roughness/metal maps at 1k, with the source, creator, "
                    "licence and SHA-256 of every map.",
            "count": len(material_rows),
            "materials": material_rows,
        })
    write_json(ACQUIRED_DATA / "decisions.json", {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "note": "Every candidate the run looked at, with its decision and the reason. A candidate is "
                "only accepted when its licence, files and validation all passed.",
        "dry_run": bool(args.dry_run),
        "counts": {
            "accepted": sum(1 for d in decisions if d.get("decision") == "accepted"),
            "rejected": sum(1 for d in decisions if d.get("decision") == "rejected"),
            "skipped": sum(1 for d in decisions if d.get("decision") == "skipped"),
        },
        "decisions": decisions,
    })
    write_report(equipment_rows, material_rows, decisions, bool(args.dry_run))
    print(f"garage acquisition: {len(equipment_rows)} real equipment, {len(material_rows)} material "
          f"sets stored; this run accepted "
          f"{sum(1 for d in decisions if d.get('decision') == 'accepted')}, rejected "
          f"{sum(1 for d in decisions if d.get('decision') == 'rejected')}, skipped "
          f"{sum(1 for d in decisions if d.get('decision') == 'skipped')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
