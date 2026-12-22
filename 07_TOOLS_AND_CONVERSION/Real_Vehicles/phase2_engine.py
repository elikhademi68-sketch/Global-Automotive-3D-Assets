#!/usr/bin/env python3
"""Phase 2 engine: global vehicle source discovery, conversion and strict reports.

Standard library only. Network access happens only in GitHub Actions; every
candidate is downloaded and validated before it is counted. Unknown licensing is
kept in ``UNKNOWN_OR_UNVERIFIED`` and is never treated as commercial permission.
"""
from __future__ import annotations

import base64
import json
import posixpath
import re
import struct
import sys
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "07_TOOLS_AND_CONVERSION" / "Real_Vehicles"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
import acquire_real_vehicles as base  # noqa: E402
import acquire_global_vehicles as v1  # noqa: E402

GLOBAL = ROOT / "GLOBAL_VEHICLE_ASSETS"
MANIFESTS = GLOBAL / "MANIFESTS"
REPORTS = GLOBAL / "REPORTS"
DEFAULT_RELEASE_TAG = "global-vehicle-glb-v2"
PHASE2_RELEASE_PREFIX = "global-vehicle-glb-"
MAX_FILE_BYTES = 128 * 1024 * 1024
STRICT_LICENSE_GROUPS = ("COMMERCIAL_ALLOWED", "NON_COMMERCIAL_ONLY", "UNKNOWN_OR_UNVERIFIED")
COMMERCIAL_LICENSES = {"CC-BY-4.0", "CC-BY-SA-4.0", "CC0-1.0", "MIT", "Apache-2.0", "MPL-2.0"}
NON_COMMERCIAL_LICENSES = {"CC-BY-NC-4.0", "CC-BY-NC-SA-4.0"}
KNOWN_LICENSES = COMMERCIAL_LICENSES | NON_COMMERCIAL_LICENSES

VEHICLE_TOKENS = {
    "car", "cars", "vehicle", "vehicles", "automobile", "automotive", "coupe", "sedan",
    "suv", "minivan", "van", "pickup", "truck", "bus", "taxi", "ambulance", "motorcycle",
    "scooter", "supercar", "buggy", "hatchback", "roadster", "wagon", "limousine",
    "forklift", "tractor", "bulldozer", "excavator", "harvester", "caravan", "camper",
    "estate", "family", "classic", "muscle", "cruiser", "dune", "dirt", "racing", "race",
    "formula", "fire", "engine", "delivery", "cargo", "cement", "garbage", "dump", "fuel",
    "baggage", "airstair", "grain", "flatbed", "armoured", "scrap",
}
EXCLUDE_PATH_TOKENS = {
    "wheel", "wheels", "tire", "tires", "tyre", "tyres", "rim", "rims", "engine", "seat",
    "seats", "door", "doors", "interior", "brake", "brakes", "suspension", "chassis",
    "texture", "textures", "normal", "preview", "thumbnail", "license", "readme", "logo",
    "card", "cards", "kitchen", "house", "chair", "tower", "plant", "tree", "bench",
    "station", "ramp", "bridge", "road", "tunnel", "street", "sidewalk", "parking", "sign",
    "lamp", "shelter", "hangar", "pavilion", "ferry", "wash", "lift", "jack", "trolley",
    "bicycle", "bike", "boat", "ship", "plane", "aircraft", "helicopter", "train", "rail",
    "railcar", "railway", "locomotive", "tram", "subway",
}
NON_ROAD_TOKENS = {
    "kapal", "ship", "galleon", "boat", "jukung", "fregat", "korvet", "aircraft", "plane",
    "pesawat", "boeing", "airbus", "atr", "helicopter", "helikopter", "glider", "drone",
    "f15", "f 15", "lokomotif", "kereta", "train", "traincar", "railcar", "railway",
    "locomotive", "tram", "subway",
}
TEVY_EXTRA_VEHICLES = {
    "electric-gt", "classic-coupe", "muscle-car", "family-sedan", "family-minivan",
    "family-estate-car", "estate-car", "city-taxi", "dune-buggy", "dirt-bike",
    "cruiser-motorcycle", "delivery-scooter", "delivery-van", "high-roof-delivery-van",
    "cargo-hauler-van", "armoured-scrap-truck", "baggage-tractor", "fire-engine",
    "cement-mixer-truck", "concrete-pump-truck", "garbage-truck", "dump-truck",
    "fuel-truck", "grain-trailer", "airstair-truck", "bumper-cars", "bumper-car-pavilion",
    "formula-car", "farm-tractor", "city-bus", "low-floor-city-bus", "electric-kick-scooter",
    "golf-cart", "forklift",
}
TEVY_TOKENS = {
    "coupe", "sedan", "suv", "minivan", "van", "pickup", "truck", "taxi", "ambulance",
    "motorcycle", "supercar", "buggy", "hatchback", "roadster", "wagon", "limousine",
}
TEVY_EXCLUDE = {"car-seat-bench", "car-door-shield-barricade", "car-ferry", "carousel",
                "bumper-car-pavilion", "bumper-cars", "abandoned-fuel-station", "fuel-station",
                "fire-station", "bus-stop", "bus-stop-drive-through", "bus-shelter", "car-wash",
                "gas-tanks", "grain-silos", "cargo-bicycle", "fire-hydrant", "engine-hoist-stand",
                "delivery-truck-fleet", "forklift-charger", "frontier-wagon-wheel",
                "truck-stop-canopy", "rail-tank-wagon", "covered-freight-wagon"}
MANUAL_REPOS = {
    "jeanpx/glb-cars", "harmasctl/3dmodel-car",
    "sebastianvasquezechavarria1234/car-showcase-3d-three.js",
    "moizahmad418/aventador-3d-configurator", "guoxk-me/car-model",
    "adamBit27/3D-Ferrari-Spyder-Car-Model-GLB", "adambit27/3D-Ferrari-Spyder-Car-Model-GLB",
    "arnayg/redline", "touhid-hz/shooter-asset-library",
}
ITERATED_SOURCE_IDS = {"cadusr-obd-car-models", "ibnuyahya-pack1", "ibnuyahya-pack2",
                       "ahnuchen-auto-atlas", "kayquer-rally-cars"}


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


def license_group_for(license_id: object, licence: object = None) -> str:
    lid = str(license_id or "")
    text = str(licence or lid)
    if lid in COMMERCIAL_LICENSES:
        return "COMMERCIAL_ALLOWED"
    if lid in NON_COMMERCIAL_LICENSES:
        return "NON_COMMERCIAL_ONLY"
    if text in COMMERCIAL_LICENSES:
        return "COMMERCIAL_ALLOWED"
    if text in NON_COMMERCIAL_LICENSES:
        return "NON_COMMERCIAL_ONLY"
    return "UNKNOWN_OR_UNVERIFIED"


def unknown_license_info(raw_label: object = None, url: object = None) -> dict[str, Any]:
    link = str(url).strip().replace("http://", "https://") if url else None
    return {
        "licence": "UNKNOWN", "license_id": None, "licence_url": link or None,
        "commercial_use_allowed": None, "redistribution_allowed": None,
        "attribution_required": None, "share_alike_required": None,
        "supported": False, "license_raw_text": str(raw_label or "licence not stated"),
    }


def availability_groups_for(licence: str | None, info: dict[str, Any]) -> list[str]:
    licence_id = info.get("license_id")
    commercial = info.get("commercial_use_allowed")
    attribution = info.get("attribution_required")
    share_alike = info.get("share_alike_required")
    groups: list[str] = []
    if licence_id:
        groups = list(v1.availability_groups(licence_id, commercial, attribution, share_alike))
    else:
        groups = ["permission_required", "unknown_rejected", "unknown_or_unverified"]
    if license_group_for(licence_id) == "UNKNOWN_OR_UNVERIFIED" and "unknown_or_unverified" not in groups:
        groups.append("unknown_or_unverified")
    return groups


# --------------------------------------------------------------------------
# GLB conversion helpers (glTF / OBJ / STL -> GLB). Binary FBX is reported as
# unsupported rather than silently guessed.
# --------------------------------------------------------------------------
def _pad4(data: bytes, fill: bytes = b"\0") -> bytes:
    remainder = len(data) % 4
    return data if remainder == 0 else data + fill * (4 - remainder)


def make_glb(json_doc: dict[str, Any], bin_data: bytes = b"") -> bytes:
    json_bytes = json.dumps(json_doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    json_chunk = _pad4(json_bytes, b" ")
    bin_chunk = _pad4(bin_data, b"\0") if bin_data else b""
    total = 12 + 8 + len(json_chunk) + ((8 + len(bin_chunk)) if bin_chunk else 0)
    out = struct.pack("<III", 0x46546C67, 2, total)
    out += struct.pack("<II", len(json_chunk), 0x4E4F534A) + json_chunk
    if bin_chunk:
        out += struct.pack("<II", len(bin_chunk), 0x004E4942) + bin_chunk
    return out


def _decode_data_uri(uri: str) -> tuple[bytes | None, str | None]:
    if not str(uri).startswith("data:"):
        return None, None
    header, _comma, payload = str(uri).partition(",")
    mime = header[5:].split(";")[0] or "application/octet-stream"
    try:
        if ";base64" in header:
            return base64.b64decode(payload), mime
        return urllib.parse.unquote_to_bytes(payload), mime
    except Exception:  # noqa: BLE001
        return None, mime


def _mime_for(uri: str) -> str:
    suffix = Path(urllib.parse.urlparse(uri).path).suffix.lower()
    return {
        ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".webp": "image/webp", ".ktx2": "image/ktx2", ".bin": "application/octet-stream",
    }.get(suffix, "application/octet-stream")


def convert_gltf_to_glb(raw: bytes, repo: str, branch: str, file_path: str,
                        fetch_bytes: Callable[[str], tuple[bytes | None, str | None]]) -> bytes:
    gltf = json.loads(raw.decode("utf-8-sig"))
    combined = bytearray()
    offsets: list[int] = []
    for index, buffer in enumerate(gltf.get("buffers") or []):
        uri = buffer.get("uri")
        if not uri:
            raise ValueError(f"glTF buffer {index} has no URI; cannot embed it")
        if str(uri).startswith("data:"):
            data, _mime = _decode_data_uri(str(uri))
            error = None if data is not None else "invalid data URI"
        else:
            relative = urllib.parse.unquote(str(uri))
            target = posixpath.normpath(posixpath.join(posixpath.dirname(file_path), relative))
            url = v1.raw_url(repo, branch, target)
            data, error = fetch_bytes(url)
        if error is not None or data is None:
            raise ValueError(f"glTF buffer {index} could not be fetched: {error or 'empty'}")
        expected = int(buffer.get("byteLength") or len(data))
        if len(data) < expected:
            raise ValueError(f"glTF buffer {index} is shorter than byteLength")
        while len(combined) % 4:
            combined.append(0)
        offsets.append(len(combined))
        combined.extend(data[:expected])
    for view in gltf.get("bufferViews") or []:
        old = int(view.get("buffer") or 0)
        if old >= len(offsets):
            raise ValueError(f"bufferView references missing buffer {old}")
        view["buffer"] = 0
        view["byteOffset"] = offsets[old] + int(view.get("byteOffset") or 0)
    for image in gltf.get("images") or []:
        if image.get("bufferView") is not None or not image.get("uri"):
            continue
        uri = str(image["uri"])
        if uri.startswith("data:"):
            data, mime = _decode_data_uri(uri)
            error = None if data is not None else "invalid data URI"
        else:
            relative = urllib.parse.unquote(uri)
            target = posixpath.normpath(posixpath.join(posixpath.dirname(file_path), relative))
            data, error = fetch_bytes(v1.raw_url(repo, branch, target))
            mime = _mime_for(uri)
        if error is not None or data is None:
            raise ValueError(f"glTF image could not be fetched: {error or 'empty'}")
        while len(combined) % 4:
            combined.append(0)
        offset = len(combined)
        combined.extend(data)
        views = gltf.setdefault("bufferViews", [])
        views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(data)})
        image["bufferView"] = len(views) - 1
        image["mimeType"] = image.get("mimeType") or mime or _mime_for(uri)
        image.pop("uri", None)
    if combined:
        gltf["buffers"] = [{"byteLength": len(combined)}]
    else:
        gltf["buffers"] = []
    return make_glb(gltf, bytes(combined))


def _glb_from_triangles(positions: list[tuple[float, float, float]],
                        indices: list[int], generator: str) -> bytes:
    if len(positions) < 3 or len(indices) < 3:
        raise ValueError("no triangles could be read")
    min_v = [round(min(p[i] for p in positions), 6) for i in range(3)]
    max_v = [round(max(p[i] for p in positions), 6) for i in range(3)]
    pos_bytes = b"".join(struct.pack("<fff", *p) for p in positions)
    idx_bytes = struct.pack("<" + "I" * len(indices), *indices)
    bin_data = pos_bytes + idx_bytes
    doc = {
        "asset": {"version": "2.0", "generator": generator},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "mode": 4}]}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(positions), "type": "VEC3",
             "min": min_v, "max": max_v},
            {"bufferView": 1, "componentType": 5125, "count": len(indices), "type": "SCALAR"},
        ],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(pos_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": len(pos_bytes), "byteLength": len(idx_bytes), "target": 34963},
        ],
        "buffers": [{"byteLength": len(bin_data)}],
    }
    return make_glb(doc, bin_data)


def convert_obj_to_glb(raw: bytes) -> bytes:
    text = raw.decode("utf-8", errors="replace")
    vertices: list[tuple[float, float, float]] = []
    triangles: list[tuple[int, int, int]] = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("v "):
            parts = line.split()
            if len(parts) >= 4:
                try:
                    vertices.append((float(parts[1]), float(parts[2]), float(parts[3])))
                except ValueError:
                    continue
        elif line.startswith("f "):
            refs = []
            for token in line.split()[1:]:
                value = token.split("/")[0]
                try:
                    idx = int(value)
                except ValueError:
                    continue
                if idx < 0:
                    idx = len(vertices) + idx
                else:
                    idx -= 1
                if 0 <= idx < len(vertices):
                    refs.append(idx)
            for i in range(1, len(refs) - 1):
                triangles.append((refs[0], refs[i], refs[i + 1]))
    if not triangles:
        raise ValueError("OBJ contains no usable faces")
    new_positions: list[tuple[float, float, float]] = []
    mapping: dict[tuple[int, int, int], int] = {}
    out_indices: list[int] = []
    for tri in triangles:
        for idx in tri:
            key = (idx, -1, -1)
            if key not in mapping:
                mapping[key] = len(new_positions)
                new_positions.append(vertices[idx])
            out_indices.append(mapping[key])
    return _glb_from_triangles(new_positions, out_indices,
                               "Global Automotive 3D Assets Phase 2 OBJ-to-GLB converter")


def convert_stl_to_glb(raw: bytes) -> bytes:
    triangles: list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]] = []
    if len(raw) >= 84:
        count = struct.unpack_from("<I", raw, 80)[0]
        if 84 + count * 50 == len(raw):
            for i in range(count):
                vals = struct.unpack_from("<12fH", raw, 84 + i * 50)
                triangles.append(((vals[3], vals[4], vals[5]), (vals[6], vals[7], vals[8]),
                                  (vals[9], vals[10], vals[11])))
    if not triangles:
        text = raw.decode("utf-8", errors="replace")
        points: list[tuple[float, float, float]] = []
        for line in text.splitlines():
            match = re.search(r"vertex\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)", line)
            if not match:
                continue
            try:
                points.append((float(match.group(1)), float(match.group(2)), float(match.group(3))))
            except ValueError:
                continue
        for i in range(0, len(points) - 2, 3):
            triangles.append((points[i], points[i + 1], points[i + 2]))
    if not triangles:
        raise ValueError("STL contains no readable triangles")
    positions: list[tuple[float, float, float]] = []
    mapping: dict[tuple[float, float, float], int] = {}
    indices: list[int] = []
    for tri in triangles:
        for point in tri:
            key = (round(point[0], 6), round(point[1], 6), round(point[2], 6))
            if key not in mapping:
                mapping[key] = len(positions)
                positions.append(point)
            indices.append(mapping[key])
    return _glb_from_triangles(positions, indices,
                               "Global Automotive 3D Assets Phase 2 STL-to-GLB converter")


def detect_source_format(data: bytes, filename: str) -> str:
    ext = Path(str(filename or "")).suffix.lower().lstrip(".")
    if data[:4] == b"glTF":
        return "glb"
    stripped = data.lstrip()
    if stripped.startswith(b"{"):
        return "gltf"
    if b"facet normal" in data[:4000] or stripped.startswith(b"solid"):
        return "stl"
    if ext == "stl":
        return "stl"
    if ext == "gltf":
        return "gltf"
    if ext == "glb":
        return "glb"
    if ext == "obj" or re.search(br"(?m)^v\s+[-+0-9]", data[:5000] or b"") or b"\nv " in data[:20000]:
        return "obj"
    return ext or "unknown"


def convert_source_to_glb(data: bytes, filename: str, repo: str, branch: str,
                          file_path: str, fetch_bytes: Callable[[str], tuple[bytes | None, str | None]]) -> tuple[bytes, str]:
    fmt = detect_source_format(data, filename)
    if fmt == "glb":
        return data, "none_needed_glb"
    if fmt == "gltf":
        return convert_gltf_to_glb(data, repo, branch, file_path, fetch_bytes), "converted_gltf_to_glb"
    if fmt == "obj":
        return convert_obj_to_glb(data), "converted_obj_to_glb"
    if fmt == "stl":
        return convert_stl_to_glb(data), "converted_stl_to_glb"
    if fmt == "fbx":
        raise ValueError("FBX conversion is not reliable in the standard-library converter; source retained as a candidate")
    raise ValueError(f"unsupported source format: {fmt or 'unknown'}")


# --------------------------------------------------------------------------
# Strict quality / Complete validation
# --------------------------------------------------------------------------
def dimensions_in_meters(metrics: dict[str, Any]) -> list[float] | None:
    dims = metrics.get("dimensions_m") if isinstance(metrics, dict) else None
    if not isinstance(dims, list) or len(dims) < 3:
        return None
    try:
        values = [abs(float(dims[i])) for i in range(3)]
    except (TypeError, ValueError):
        return None
    if metrics.get("unit_guess") == "millimeters":
        return [v / 1000.0 for v in values]
    return values


def strict_complete_checks(glb: Any, metrics: dict[str, Any], size_bytes: int) -> dict[str, Any]:
    joined = " ".join(base.norm_text(part) for part in getattr(glb, "parts", []) or [])
    parts = base.detect_parts(getattr(glb, "parts", []) or [])
    body_tokens = ("body", "shell", "exterior", "coachwork", "chassis", "frame", "base", "paint")
    wheel_tokens = ("wheel", "wheels", "tire", "tires", "tyre", "tyres", "rim")
    exterior_tokens = ("body", "window", "glass", "light", "lamp", "headlight", "taillight",
                       "door", "bumper", "hood", "bonnet", "mirror", "grille", "spoiler",
                       "trunk", "boot", "fender", "quarter", "roof", "panel", "windshield")
    dims = dimensions_in_meters(metrics)
    max_m = max(dims) if dims else 0.0
    return {
        "glb_container_valid": bool(getattr(glb, "valid", False)),
        "geometry_valid": bool(getattr(glb, "valid", False) and getattr(glb, "meshes", 0) > 0
                              and getattr(glb, "triangles", 0) >= 1000),
        "triangles_minimum": int(getattr(glb, "triangles", 0)) >= 1000,
        "bounding_box_plausible_car_size": bool(metrics.get("plausible_car_size")),
        "vehicle_scale_meters": bool(dims and 1.4 <= max_m <= 9.0),
        "geometry_dimensions_positive": bool(dims and all(v > 0 for v in dims)),
        "body_parts": ("body" in parts) or any(base.has_token(joined, t) for t in body_tokens),
        "wheels_tires": ("wheels" in parts) or any(base.has_token(joined, t) for t in wheel_tokens),
        "major_exterior_parts": any(base.has_token(joined, t) for t in exterior_tokens),
        "textures_or_materials": bool(getattr(glb, "textures", 0) > 0 or getattr(glb, "images", 0) > 0
                                      or getattr(glb, "materials", 0) >= 2),
        "render_performance_budget": bool(getattr(glb, "triangles", 0) <= 2_000_000 and size_bytes <= MAX_FILE_BYTES),
    }


def all_checks_true(checks: dict[str, Any]) -> bool:
    return all(bool(value) for value in checks.values() if isinstance(value, bool)) and bool(checks)


def quality_grade(glb: Any, checks: dict[str, Any], strict_all: bool) -> str:
    triangles = int(getattr(glb, "triangles", 0) or 0)
    textures = int(getattr(glb, "textures", 0) or 0) + int(getattr(glb, "images", 0) or 0)
    materials = int(getattr(glb, "materials", 0) or 0)
    if bool(getattr(glb, "valid", False)):
        if strict_all and triangles >= 5000 and textures > 0 and materials >= 3:
            return "excellent"
        if strict_all or (triangles >= 1000 and (textures > 0 or materials >= 2)):
            return "good"
        if triangles >= 1000:
            return "fair"
        return "low"
    return "invalid"


def visual_quality_summary(glb: Any, checks: dict[str, Any], grade: str) -> dict[str, Any]:
    return {
        "grade": grade,
        "textures": int(getattr(glb, "textures", 0) or 0),
        "images": int(getattr(glb, "images", 0) or 0),
        "materials": int(getattr(glb, "materials", 0) or 0),
        "missing_or_weak_checks": [k for k, v in checks.items() if isinstance(v, bool) and not v],
    }


# --------------------------------------------------------------------------
# Candidate discovery adapters
# --------------------------------------------------------------------------
def _repo_meta(repo: str) -> tuple[dict[str, Any] | None, str | None]:
    data, error = v1.github_json(f"https://api.github.com/repos/{repo}")
    return (data if isinstance(data, dict) else None), error


def _probe_tree(repo: str, branch: str) -> tuple[dict[str, dict[str, Any]], str | None]:
    tree = v1.github_tree(repo, branch)
    if not tree:
        return {}, "empty tree or GitHub API error"
    return {str(x.get("path")): x for x in tree if isinstance(x, dict)}, None


def manual_unknown_raw_candidates(known: dict[str, tuple[str, str | None]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Explicitly evidenced real-vehicle repos with unknown/restricted per-asset licence."""
    sources: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []
    fixed: dict[str, list[dict[str, Any]]] = {
        "jeanpx/glb-cars": [
            {"path": "2009_audi_q7_v12_tdi.glb", "name": "Audi Q7 V12 TDI 2009", "brand": "Audi", "model": "Q7 V12 TDI", "year": 2009},
            {"path": "2009_lamborghini_gallardo_lp560-4_spyder.glb", "name": "Lamborghini Gallardo LP560-4 Spyder 2009", "brand": "Lamborghini", "model": "Gallardo LP560-4 Spyder", "year": 2009},
            {"path": "2025_chevrolet_corvette_zr1-v1.glb", "name": "Chevrolet Corvette ZR1 2025 v1", "brand": "Chevrolet", "model": "Corvette ZR1", "year": 2025, "variant": "v1"},
            {"path": "2025_chevrolet_corvette_zr1.glb", "name": "Chevrolet Corvette ZR1 2025", "brand": "Chevrolet", "model": "Corvette ZR1", "year": 2025},
        ],
        "harmasctl/3dmodel-car": [
            {"path": "ac_-_bmw_1m_free.glb", "name": "BMW 1M (Assetto Corsa)", "brand": "BMW", "model": "1M"},
            {"path": "bmw_m4_f82.glb", "name": "BMW M4 F82", "brand": "BMW", "model": "M4", "generation": "F82"},
        ],
        "sebastianvasquezechavarria1234/car-showcase-3d-three.js": [
            {"path": "models/MustangGT3-77.glb", "name": "Ford Mustang GT3-77", "brand": "Ford", "model": "Mustang GT3-77"},
        ],
        "moizahmad418/aventador-3d-configurator": [
            {"path": "src/static/assets/aventador/model.glb", "name": "Lamborghini Aventador", "brand": "Lamborghini", "model": "Aventador"},
        ],
        "guoxk-me/car-model": [
            {"path": "assets/yu7.glb", "name": "Xiaomi YU7", "brand": "Xiaomi", "model": "YU7", "country": "China"},
        ],
        "adambit27/3D-Ferrari-Spyder-Car-Model-GLB": [
            {"path": "2021_ferrari_sf90_spider.glb", "name": "Ferrari SF90 Spider 2021", "brand": "Ferrari", "model": "SF90 Spider", "year": 2021},
        ],
    }
    for repo, rows in fixed.items():
        meta, meta_error = _repo_meta(repo)
        branch = str((meta or {}).get("default_branch") or "main")
        tree, tree_error = _probe_tree(repo, branch)
        license_obj = (meta or {}).get("license") if isinstance((meta or {}).get("license"), dict) else {}
        api_spdx = str(license_obj.get("spdx_id") or "") if license_obj else ""
        license_files = [p for p in tree if Path(p).name.upper().startswith("LICENSE")]
        repo_license_note = f"GitHub API license: {api_spdx or 'none'}; LICENSE file(s): {', '.join(license_files) or 'none'}."
        if repo.lower() == "moizahmad418/aventador-3d-configurator":
            licence_evidence = ("Repository LICENSE is MIT, but README credits tf3dm.com for the model; "
                                "per-model asset licence is not established, so it stays UNKNOWN_OR_UNVERIFIED. " + repo_license_note)
        else:
            licence_evidence = ("Per-asset licence has not been established from a licence file or a README "
                                "licence statement; kept in UNKNOWN_OR_UNVERIFIED. " + repo_license_note)
        source_id = "github-" + base.lower_slug(repo)
        source_url = f"https://github.com/{repo}"
        sources.append({
            "source_id": source_id, "repo": repo, "branch": branch, "url": source_url,
            "kind": "github_manual_unknown_license", "license_status": "unknown",
            "license_evidence": licence_evidence, "api_spdx": api_spdx,
            "tree_error": tree_error, "repo_meta_error": meta_error,
            "license_files": license_files, "candidates": len(rows), "checked_on": now_iso(),
        })
        for row in rows:
            path = str(row["path"])
            info = tree.get(path)
            exists = bool(info) if tree else None
            auth = row.get("authenticity_evidence")
            if not auth:
                if repo.lower() == "jeanpx/glb-cars":
                    auth = f"File name and repository README state '{row['name']}'; model is a real production vehicle, uploaded as a GLB in {repo}."
                elif repo.lower() == "harmasctl/3dmodel-car":
                    auth = f"File name and repository title identify '{row['name']}'; Assetto Corsa car model asset; real production vehicle."
                elif repo.lower().endswith("car-showcase-3d-three.js"):
                    auth = "Repository README names the model 'Ford Mustang GT3-77' racing car and links this GLB; real Ford Mustang racing vehicle, not fictional."
                elif repo.lower() == "moizahmad418/aventador-3d-configurator":
                    auth = "Repository README and blender source identify the Lamborghini Aventador model; real production vehicle."
                elif repo.lower() == "guoxk-me/car-model":
                    auth = "README names Xiaomi YU7 and says the asset is a non-official display model based on the real car; references/yu7 contains dimensions and configuration evidence."
                else:
                    auth = f"File name identifies '{row['name']}'; repository describes the real production vehicle model."
            candidates.append({
                "source_id": source_id, "source_repo": repo, "source_branch": branch,
                "source_candidate_id": Path(path).stem,
                "source_name": row["name"], "brand": row.get("brand") or "Generic",
                "model": row.get("model") or row["name"], "year": row.get("year"),
                "generation": row.get("generation"), "variant": row.get("variant"),
                "country_hint": row.get("country"), "is_real": True, "is_concept": False,
                "source_kind": "github_manual_unknown_license",
                "file_path": path, "download_url": v1.raw_url(repo, branch, path),
                "source_url": f"https://github.com/{repo}/blob/{branch}/{urllib.parse.quote(path, safe='/')}",
                "source_page": source_url, "author": repo.split("/")[0],
                "credit": f"{repo} — per-asset licence not established (UNKNOWN_OR_UNVERIFIED)",
                "license_raw": "unknown", "license_group": "UNKNOWN_OR_UNVERIFIED",
                "licence_info": unknown_license_info("unknown", source_url),
                "licence_evidence": licence_evidence + f" File path: {path}.",
                "authenticity_evidence": auth,
                "original_filename": Path(path).name,
                "thumbnail_url": None, "size_hint_bytes": (info or {}).get("size"),
                "file_exists_in_tree": exists, "repo_tree_error": tree_error,
                "license_group_reason": "no established per-asset licence; never assumed commercial",
            })
    # Redline has JS shape definitions, not GLBs: record the source health and
    # keep it in the discovery queue rather than pretending a GLB exists.
    redline_meta, redline_error = _repo_meta("ArnayG/redline")
    redline_branch = str((redline_meta or {}).get("default_branch") or "main")
    redline_tree, redline_tree_error = _probe_tree("ArnayG/redline", redline_branch)
    sources.append({
        "source_id": "arnayg-redline", "repo": "ArnayG/redline", "branch": redline_branch,
        "url": "https://github.com/ArnayG/redline", "kind": "javascript_shape_catalogue",
        "license_status": "unknown",
        "license_evidence": "README/tree list real manufacturer low-poly car shapes built in JavaScript; no exported GLB files and no licence statement observed.",
        "tree_error": redline_tree_error, "repo_meta_error": redline_error,
        "license_files": [p for p in redline_tree if Path(p).name.upper().startswith("LICENSE")],
        "candidate_note": "53 real manufacturer names as JS shape definitions (not GLB); conversion needs executing JS geometry builders, so no GLB counted yet.",
        "checked_on": now_iso(),
    })
    # CC0 shooter library: generic low-poly vehicles, not real production cars.
    shooter_meta, shooter_error = _repo_meta("Touhid-HZ/shooter-asset-library")
    shooter_branch = str((shooter_meta or {}).get("default_branch") or "main")
    shooter_tree, shooter_tree_error = _probe_tree("Touhid-HZ/shooter-asset-library", shooter_branch)
    vehicle_paths = []
    for path, info in shooter_tree.items():
        low = base.norm_text(path)
        if path.lower().endswith(".glb") and any(base.has_token(low, t) for t in ("car", "vehicle", "truck", "van", "bus", "motorcycle")) \
                and not any(base.has_token(low, t) for t in ("texture", "wheel", "tire", "tyre", "rim", "engine")):
            vehicle_paths.append((path, info))
    vehicle_paths.sort(key=lambda item: str(item[0]))
    sources.append({
        "source_id": "touhid-shooter-asset-library", "repo": "Touhid-HZ/shooter-asset-library",
        "branch": shooter_branch, "url": "https://github.com/Touhid-HZ/shooter-asset-library",
        "kind": "cc0_generic_low_poly_library", "license_status": "known",
        "license_evidence": "Repository README/LICENSE states CC0; models are generic low-poly game assets, not real production vehicles.",
        "tree_error": shooter_tree_error, "repo_meta_error": shooter_error,
        "license_files": [p for p in shooter_tree if Path(p).name.upper().startswith("LICENSE")],
        "candidates": len(vehicle_paths[:24]),
        "candidate_note": f"{len(vehicle_paths)} GLB paths matched a vehicle keyword; generic only, not counted as real.",
        "checked_on": now_iso(),
    })
    for path, info in vehicle_paths[:24]:
        name = Path(path).stem.replace("_", " ").replace("-", " ").title()
        candidates.append({
            "source_id": "touhid-shooter-asset-library", "source_repo": "Touhid-HZ/shooter-asset-library",
            "source_branch": shooter_branch, "source_candidate_id": Path(path).stem,
            "source_name": name, "brand": "Generic", "model": name, "year": None,
            "generation": None, "variant": None, "country_hint": None,
            "is_real": False, "is_concept": False, "source_kind": "cc0_generic_low_poly_library",
            "file_path": path, "download_url": v1.raw_url("Touhid-HZ/shooter-asset-library", shooter_branch, path),
            "source_url": f"https://github.com/Touhid-HZ/shooter-asset-library/blob/{shooter_branch}/{urllib.parse.quote(path, safe='/')}",
            "source_page": "https://github.com/Touhid-HZ/shooter-asset-library",
            "author": "Touhid-HZ", "credit": "Touhid-HZ/shooter-asset-library — CC0 1.0 (generic low-poly vehicle)",
            "license_raw": "CC0 1.0", "license_group": "COMMERCIAL_ALLOWED",
            "licence_info": v1.global_license_info("CC0-1.0"),
            "licence_evidence": "Touhid-HZ/shooter-asset-library README/LICENSE states CC0 1.0; generic low-poly asset, not a real production vehicle.",
            "authenticity_evidence": "Generic low-poly game vehicle asset; not claimed as a real production vehicle.",
            "original_filename": Path(path).name,
            "thumbnail_url": None, "size_hint_bytes": info.get("size"), "file_exists_in_tree": True,
        })
    return candidates, sources


def tevy_raw_candidates(limit: int = 60) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    data, error = base.request_bytes("https://tevy.dev/sitemap.xml", max_bytes=4_000_000, timeout=45, retries=2)
    meta: dict[str, Any] = {"source_id": "tevy-dev", "url": "https://tevy.dev", "checked_on": now_iso(),
                            "error": error, "candidates": 0}
    if error is not None or data is None:
        return [], meta
    text = data.decode("utf-8", errors="replace")
    slugs = []
    for match in re.finditer(r"<loc>https://tevy\.dev/models/([a-z0-9-]+)</loc>", text):
        slug = match.group(1)
        if slug not in slugs:
            slugs.append(slug)
    chosen = []
    for slug in slugs:
        norm = base.norm_text(slug)
        if slug in TEVY_EXCLUDE or any(base.has_token(norm, token) for token in NON_ROAD_TOKENS):
            continue
        if "debris" in slug or "wagon-wheel" in slug:
            continue
        if slug in TEVY_EXTRA_VEHICLES or any(base.has_token(norm, token) for token in TEVY_TOKENS):
            if slug in {"car-seat-bench", "car-door-shield-barricade", "car-ferry", "carousel"}:
                continue
            chosen.append(slug)
    chosen = sorted(chosen)[:limit]
    candidates = []
    for slug in chosen:
        name = " ".join(part.capitalize() for part in slug.split("-"))
        candidates.append({
            "source_id": "tevy-dev", "source_repo": "tevy-dev/tevy", "source_branch": "main",
            "source_candidate_id": slug, "source_name": name, "brand": "Generic", "model": name,
            "year": None, "generation": None, "variant": None, "country_hint": None,
            "is_real": False, "is_concept": False, "source_kind": "cc0_generic_vehicle",
            "file_path": f"models/{slug}/lod0.glb",
            "download_url": f"https://tevy.dev/models/{slug}/lod0.glb",
            "source_url": f"https://tevy.dev/models/{slug}",
            "source_page": f"https://tevy.dev/models/{slug}", "author": "tevy.dev",
            "credit": f"{name} — tevy.dev — CC0 1.0",
            "license_raw": "CC0 1.0", "license_group": "COMMERCIAL_ALLOWED",
            "licence_info": v1.global_license_info("CC0-1.0"),
            "licence_evidence": "tevy.dev README: 'Models: CC0 1.0'; model page: 'free CC0 3D model'; published lod0.glb URL used, with SHA-256 recorded in the manifest and the immutable copy uploaded to the GitHub Release.",
            "authenticity_evidence": "Generic vehicle model made by tevy.dev; not claimed as a real production vehicle.",
            "original_filename": f"{slug}.glb", "thumbnail_url": None, "size_hint_bytes": None,
        })
    meta.update({"candidates": len(candidates), "slugs_scanned": len(slugs),
                 "note": "All tevy.dev models are CC0 1.0; vehicle-keyword slugs only; published lod0.glb URLs are SHA-256 recorded and uploaded as immutable Release assets."})
    return candidates, meta


def khronos_raw_candidates() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    url = "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/ToyCar/glTF-Binary/ToyCar.glb"
    source_url = "https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/ToyCar"
    evidence = ("Models/ToyCar/LICENSE.md: all model files are CC0-1.0; metadocumentation is CC-BY-4.0; "
                "this model is a Toy Car, generic, not a real production vehicle.")
    cand = {
        "source_id": "khronos-gltf-sample-assets", "source_repo": "KhronosGroup/glTF-Sample-Assets",
        "source_branch": "main", "source_candidate_id": "toycar", "source_name": "Toy Car",
        "brand": "Generic", "model": "Toy Car", "year": None, "generation": None, "variant": None,
        "country_hint": None, "is_real": False, "is_concept": False, "source_kind": "cc0_gltf_sample_asset",
        "file_path": "Models/ToyCar/glTF-Binary/ToyCar.glb", "download_url": url,
        "source_url": source_url, "source_page": source_url, "author": "Khronos Group",
        "credit": "Toy Car — Khronos glTF-Sample-Assets — CC0 1.0",
        "license_raw": "CC0-1.0", "license_group": "COMMERCIAL_ALLOWED",
        "licence_info": v1.global_license_info("CC0-1.0"), "licence_evidence": evidence,
        "authenticity_evidence": "Generic toy car sample model; not claimed as a real production vehicle.",
        "original_filename": "ToyCar.glb", "thumbnail_url": None, "size_hint_bytes": None,
    }
    return [cand], {"source_id": "khronos-gltf-sample-assets", "url": source_url,
                    "kind": "cc0_gltf_sample_asset", "license_status": "known",
                    "license_evidence": evidence, "checked_on": now_iso(), "candidates": 1}


def dynamic_github_raw_candidates(known: dict[str, tuple[str, str | None]], max_repos: int = 18,
                                   max_candidates: int = 30) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    queries = [
        "car glb model", "vehicle glb model", "car 3d model glb", "supercar glb", "porsche glb",
        "bmw glb", "ferrari glb", "lamborghini glb", "toyota glb", "tesla glb", "car gltf model",
        "vehicle 3d model obj", "car model glb pack", "real car 3d model",
    ]
    sources: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []
    query_log: list[dict[str, Any]] = []
    seen_repos: set[str] = set()
    for query in queries:
        url = ("https://api.github.com/search/repositories?q=" + urllib.parse.quote(query)
               + "&per_page=5&sort=stars")
        data, error = v1.github_json(url)
        item_log = {"query": query, "error": error, "repositories": []}
        if error or not isinstance(data, dict):
            query_log.append(item_log)
            continue
        for item in data.get("items") or []:
            if not isinstance(item, dict):
                continue
            full = str(item.get("full_name") or "")
            if not full or full.lower() in seen_repos or full in MANUAL_REPOS or full.lower() in {r.lower() for r in MANUAL_REPOS}:
                continue
            if full.lower() in ("cadusr/obd-car-models", "ibnuyahya/sim-models-pack1", "ibnuyahya/sim-models-pack2",
                                "ahnuchen/auto-atlas", "kayquer/rally-cars-low-poly-3d-models"):
                continue
            seen_repos.add(full.lower())
            item_log["repositories"].append(full)
            if len(seen_repos) > max_repos or len(candidates) >= max_candidates:
                break
            repo_meta, meta_error = _repo_meta(full)
            if meta_error or not isinstance(repo_meta, dict):
                sources.append({"source_id": "github-" + base.lower_slug(full), "repo": full,
                                "url": f"https://github.com/{full}", "kind": "github_discovery",
                                "status": "metadata_error", "error": meta_error, "checked_on": now_iso()})
                continue
            branch = str(repo_meta.get("default_branch") or "main")
            tree, tree_error = _probe_tree(full, branch)
            if tree_error or not tree:
                sources.append({"source_id": "github-" + base.lower_slug(full), "repo": full,
                                "url": f"https://github.com/{full}", "kind": "github_discovery",
                                "status": "tree_error", "error": tree_error, "checked_on": now_iso()})
                continue
            license_obj = repo_meta.get("license") if isinstance(repo_meta.get("license"), dict) else {}
            spdx = str(license_obj.get("spdx_id") or "") if license_obj else ""
            license_files = [p for p in tree if Path(p).name.upper().startswith("LICENSE")]
            supported = v1.global_license_info(spdx or "").get("supported") is True
            if supported and license_files:
                info = v1.global_license_info(spdx)
                group = license_group_for(info.get("license_id"))
                evidence = (f"GitHub API reports repository license {spdx}; tree contains {', '.join(license_files[:3])}. "
                            "Repository-level license is used as per-file evidence for this discovered GLB.")
            else:
                info = unknown_license_info(spdx or "unknown", f"https://github.com/{full}")
                group = "UNKNOWN_OR_UNVERIFIED"
                supported = False
                evidence = (f"GitHub API license: {spdx or 'none'}; LICENSE files in tree: {', '.join(license_files) or 'none'}. "
                            "Per-asset license not verified; kept in UNKNOWN_OR_UNVERIFIED and never assumed commercial.")
            repo_candidates = []
            for path, blob in sorted(tree.items()):
                low_path = base.norm_text(path)
                if not str(path).lower().endswith((".glb", ".gltf", ".obj", ".stl")):
                    continue
                if int(blob.get("size") or 0) > MAX_FILE_BYTES:
                    continue
                if any(base.has_token(low_path, token) for token in EXCLUDE_PATH_TOKENS):
                    continue
                if not any(base.has_token(low_path, token) for token in VEHICLE_TOKENS):
                    continue
                name = Path(path).stem.replace("_", " ").replace("-", " ").strip()
                if not name:
                    continue
                brand, model, country, is_real = v1.identify_vehicle(name, known)
                repo_candidates.append((path, blob, name, brand, model, country, is_real))
                if len(repo_candidates) >= 3:
                    break
            if not repo_candidates:
                sources.append({"source_id": "github-" + base.lower_slug(full), "repo": full,
                                "branch": branch, "url": f"https://github.com/{full}",
                                "kind": "github_discovery", "license_status": "known" if supported else "unknown",
                                "license_evidence": evidence, "tree_error": None, "checked_on": now_iso(),
                                "candidate_note": "tree inspected; no vehicle-like GLB/glTF/OBJ/STL file matched"})
                continue
            source_id = "github-" + base.lower_slug(full)
            sources.append({"source_id": source_id, "repo": full, "branch": branch,
                            "url": f"https://github.com/{full}", "kind": "github_discovery",
                            "license_status": "known" if supported else "unknown",
                            "license_evidence": evidence, "tree_error": None,
                            "repo_license_api": spdx or None, "license_files": license_files,
                            "candidates": len(repo_candidates), "checked_on": now_iso()})
            for path, blob, name, brand, model, country, is_real in repo_candidates:
                if len(candidates) >= max_candidates:
                    break
                candidates.append({
                    "source_id": source_id, "source_repo": full, "source_branch": branch,
                    "source_candidate_id": Path(path).stem, "source_name": name,
                    "brand": brand if is_real else "Generic",
                    "model": model if is_real else name, "year": None, "generation": None,
                    "variant": None, "country_hint": country, "is_real": is_real,
                    "is_concept": False, "source_kind": "github_discovery",
                    "file_path": path, "download_url": v1.raw_url(full, branch, path),
                    "source_url": f"https://github.com/{full}/blob/{branch}/{urllib.parse.quote(path, safe='/')}",
                    "source_page": f"https://github.com/{full}",
                    "author": full.split("/")[0],
                    "credit": f"{full} — {spdx or 'licence not stated'} ({'known' if supported else 'unknown'})",
                    "license_raw": spdx or "unknown", "license_group": group,
                    "licence_info": info, "licence_evidence": evidence + f" File path: {path}.",
                    "authenticity_evidence": (
                        f"Discovered GLB/glTF path '{path}' in {full}; brand/model identified from file name '{name}' as a real production vehicle."
                        if is_real else
                        f"Discovered vehicle-like file '{path}' in {full}; treated as generic, not counted as real production vehicle."
                    ),
                    "original_filename": Path(path).name, "thumbnail_url": None,
                    "size_hint_bytes": blob.get("size"), "file_exists_in_tree": True,
                    "license_group_reason": "repository license evidence" if supported else "license not verified",
                })
        query_log.append(item_log)
        if len(seen_repos) >= max_repos or len(candidates) >= max_candidates:
            break
    return candidates, sources, query_log


def collect_raw_discovery(known: dict[str, tuple[str, str | None]],
                           include_dynamic: bool = True) -> dict[str, Any]:
    """Stage A: run every source adapter and return raw candidates + health evidence."""
    candidates: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    meta: dict[str, Any] = {"generated_on": now_iso(), "queries": [], "source_errors": [], "notes": []}
    # Existing pack adapters (new rows may appear upstream; already-known rows are skipped later).
    for repo, branch, sid in (("ibnuyahya/sim-models-pack1", "main", "ibnuyahya-pack1"),
                              ("ibnuyahya/sim-models-pack2", "main", "ibnuyahya-pack2")):
        try:
            pack, pack_meta = v1.build_pack_candidates(repo, branch, sid, known)
        except Exception as exc:  # noqa: BLE001
            pack, pack_meta = [], {"source_id": sid, "repo": repo, "error": str(exc)}
        candidates.extend(pack)
        meta["source_errors" if pack_meta.get("error") else "notes"].append(pack_meta)
        sources.append({"source_id": sid, "repo": repo, "url": f"https://github.com/{repo}",
                        "kind": "existing_vehicle_pack", "license_status": "per_model_known",
                        "license_evidence": "CREDITS.md gives each row's own licence; acquired rows are re-used and not re-downloaded.",
                        "checked_on": now_iso(), "candidates": len(pack),
                        "error": pack_meta.get("error"), "rows": pack_meta.get("rows")})
    try:
        atlas = v1.auto_atlas_candidate(known)
        candidates.append(atlas)
        sources.append({"source_id": "ahnuchen-auto-atlas", "repo": "ahnuchen/auto-atlas",
                        "url": "https://github.com/ahnuchen/auto-atlas", "kind": "existing_single_asset",
                        "license_status": "known", "license_evidence": atlas.get("licence_evidence"),
                        "checked_on": now_iso(), "candidates": 1})
    except Exception as exc:  # noqa: BLE001
        meta["source_errors"].append({"source_id": "ahnuchen-auto-atlas", "error": str(exc)})
    try:
        kay, kay_meta = v1.kayquer_candidates(known)
        candidates.extend(kay)
        sources.append({"source_id": "kayquer-rally-cars", "repo": "kayquer/rally-cars-low-poly-3d-models",
                        "url": "https://github.com/kayquer/rally-cars-low-poly-3d-models",
                        "kind": "fictional_low_poly_pack", "license_status": "known",
                        "license_evidence": kay_meta.get("note") or "README/LICENSE state CC0 and fictional cars.",
                        "checked_on": now_iso(), "candidates": len(kay), "error": kay_meta.get("error")})
    except Exception as exc:  # noqa: BLE001
        meta["source_errors"].append({"source_id": "kayquer-rally-cars", "error": str(exc)})
    # New Phase 2 adapters.
    manual, manual_sources = manual_unknown_raw_candidates(known)
    candidates.extend(manual)
    sources.extend(manual_sources)
    tevy, tevy_meta = tevy_raw_candidates()
    candidates.extend(tevy)
    sources.append({"source_id": "tevy-dev", "url": "https://tevy.dev", "kind": "cc0_generic_vehicles",
                    "license_status": "known", "license_evidence": "tevy.dev README: Models CC0 1.0 for any use.",
                    "checked_on": tevy_meta.get("checked_on"), "candidates": tevy_meta.get("candidates", 0),
                    "error": tevy_meta.get("error")})
    khronos, khronos_meta = khronos_raw_candidates()
    candidates.extend(khronos)
    sources.append(khronos_meta)
    if include_dynamic:
        dyn, dyn_sources, query_log = dynamic_github_raw_candidates(known)
        candidates.extend(dyn)
        sources.extend(dyn_sources)
        meta["queries"] = query_log
        meta["dynamic_candidates"] = len(dyn)
    else:
        meta["notes"].append("dynamic GitHub discovery skipped by option")
    # v1 discovery metadata (GitHub/HF/Sketchfab/Wikimedia) is evidence only.
    try:
        meta["automated_discovery"] = v1.discover_sources()
    except Exception as exc:  # noqa: BLE001
        meta["automated_discovery"] = {"error": str(exc)}
    meta["raw_candidates"] = len(candidates)
    meta["sources_checked"] = len(sources)
    meta["source_status"] = sources
    return {"meta": meta, "candidates": candidates, "sources": sources}


def normalize_raw_candidate(raw: dict[str, Any], known: dict[str, tuple[str, str | None]]) -> dict[str, Any] | None:
    """Stage B: identify brand/model/year/generation and normalise licence facts."""
    cand = dict(raw)
    name = str(cand.get("source_name") or cand.get("name") or "").strip()
    if not name:
        return None
    brand = str(cand.get("brand") or "Generic").strip() or "Generic"
    model = str(cand.get("model") or name).strip() or name
    is_real = bool(cand.get("is_real"))
    is_concept = bool(cand.get("is_concept"))
    if "brand" not in cand or "is_real" not in cand:
        brand, model, country, is_real = v1.identify_vehicle(name, known)
        cand["brand"], cand["model"], cand["country_hint"], cand["is_real"] = brand, model, country, is_real
    if is_concept:
        is_real = False
    year = cand.get("year")
    year_basis = "source_metadata" if year is not None else "not_stated"
    model_years = cand.get("model_years")
    if year is None:
        extracted_year, extracted_basis, extracted_years = v1.extract_year_any(
            name, str(cand.get("credit") or ""), str(cand.get("source_url") or ""))
        if extracted_year is not None:
            year, year_basis, model_years = extracted_year, extracted_basis, extracted_years
    generation = cand.get("generation") or base.extract_generation(
        cand.get("source_page"), cand.get("source_url"), name,
        cand.get("source_candidate_id"), str(cand.get("credit") or ""),
    )
    variant = cand.get("variant")
    if not variant:
        cid = str(cand.get("source_candidate_id") or "")
        match = re.search(r"(?:^|[-_ ])(v\d+)(?:$|[-_ ])", cid, flags=re.IGNORECASE)
        if match:
            variant = match.group(1).lower()
    # Licence facts: use the explicit licence_info when present; never invent a licence.
    info = cand.get("licence_info") if isinstance(cand.get("licence_info"), dict) else None
    if not info:
        raw_license = str(cand.get("license_raw") or cand.get("licence") or "").strip()
        info = v1.global_license_info(raw_license) if raw_license else unknown_license_info("licence not stated")
    if not info.get("supported"):
        if not info.get("licence"):
            info = unknown_license_info(str(cand.get("license_raw") or "licence not stated"), cand.get("source_url"))
        else:
            info = unknown_license_info(str(info.get("licence") or "unknown"), cand.get("licence_url") or cand.get("source_url"))
    licence_id = info.get("license_id") or info.get("licence")
    if licence_id not in KNOWN_LICENSES:
        licence_id = None
        info = unknown_license_info(str(info.get("license_raw_text") or info.get("licence") or "licence not stated"),
                                    info.get("licence_url") or cand.get("licence_url") or cand.get("source_url"))
    group = license_group_for(licence_id)
    if group == "UNKNOWN_OR_UNVERIFIED":
        # Never let an unknown licence acquire a commercial flag by accident.
        info = {
            "licence": "UNKNOWN", "license_id": None,
            "licence_url": info.get("licence_url") or cand.get("licence_url") or cand.get("source_url"),
            "commercial_use_allowed": None, "redistribution_allowed": None,
            "attribution_required": None, "share_alike_required": None,
            "supported": False, "license_raw_text": info.get("license_raw_text") or "licence not stated",
        }
    else:
        info = dict(info)
        info["licence"] = licence_id
        info["license_id"] = licence_id
        info["supported"] = True
    evidence = str(cand.get("licence_evidence") or "").strip()
    if not evidence:
        evidence = (f"Source {cand.get('source_repo') or cand.get('source_id')} file {cand.get('file_path')}; "
                    f"licence statement: {info.get('license_raw_text') or 'not stated'}.")
    if not str(cand.get("authenticity_evidence") or "").strip():
        cand["authenticity_evidence"] = (
            f"Source {cand.get('source_page') or cand.get('source_url')} names '{name}' as a real production vehicle."
            if is_real else
            f"Source {cand.get('source_page') or cand.get('source_url')} publishes '{name}' as a generic "
            + ("/fictional concept vehicle, not claimed as real production." if is_concept else "vehicle, not claimed as real production.")
        )
    cand.update({
        "source_name": name, "brand": brand, "model": model, "year": year,
        "year_basis": year_basis, "model_years": model_years or (str(year) if year else None),
        "generation": generation, "variant": variant or "UNSPECIFIED",
        "is_real": bool(is_real and not is_concept), "is_concept": bool(is_concept),
        "licence_info": info, "licence": info["licence"], "license_id": info["license_id"],
        "licence_url": info.get("licence_url"), "license_raw_text": info.get("license_raw_text"),
        "commercial_use_allowed": info.get("commercial_use_allowed"),
        "redistribution_allowed": info.get("redistribution_allowed"),
        "attribution_required": info.get("attribution_required"),
        "share_alike_required": info.get("share_alike_required"),
        "license_group": group, "availability_groups": availability_groups_for(info["licence"], info),
        "licence_evidence": evidence,
        "licence_evidence_date": now_iso()[:10],
        "original_filename": cand.get("original_filename") or Path(str(cand.get("file_path") or "")).name,
        "source_candidate_id": str(cand.get("source_candidate_id") or base.lower_slug(cand.get("source_name"))),
        "country_hint": cand.get("country_hint") if cand.get("country_hint") else None,
    })
    return cand


def dedupe_key(record: dict[str, Any]) -> str:
    return v1.dedupe_key(record)


def _dims_tuple(record: dict[str, Any]) -> tuple[float, float, float] | None:
    metrics = record.get("bounding_box")
    if not isinstance(metrics, dict):
        return None
    dims = dimensions_in_meters(metrics)
    if not dims:
        return None
    return tuple(sorted(dims))  # type: ignore[return-value]


def geometry_duplicate(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Near-duplicate only when identity AND geometry are nearly identical.

    Filename alone is never enough: different GLBs of the same model (for
    example a Corvette ZR1 variant with different geometry) are both kept.
    """
    for key in ("brand", "model", "year", "generation"):
        if base.norm_text(a.get(key)) != base.norm_text(b.get(key)):
            return False
    ta = int(a.get("triangle_count") or 0)
    tb = int(b.get("triangle_count") or 0)
    if ta <= 0 or tb <= 0:
        return False
    if abs(ta - tb) > max(1, int(max(ta, tb) * 0.005)):
        return False
    da, db = _dims_tuple(a), _dims_tuple(b)
    if not da or not db:
        return False
    if any(abs(x - y) > max(0.005, abs(y) * 0.01) for x, y in zip(da, db)):
        return False
    return True


def deduplicate_new_records(previous: list[dict[str, Any]], new_records: list[dict[str, Any]]
                            ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Stage F: keep previous records untouched; reject SHA and near-geometry duplicates."""
    ordered_previous = sorted(previous, key=lambda r: (str(r.get("vehicle_id") or "")))
    seen_sha = {str(r.get("sha256")): str(r.get("vehicle_id")) for r in ordered_previous if r.get("sha256")}
    seen_sources = {(str(r.get("source_id")), str(r.get("source_candidate_id"))) for r in ordered_previous}
    seen_files = {(str(r.get("source_id")), str(r.get("original_filename") or r.get("filename"))) for r in ordered_previous}
    accepted: list[dict[str, Any]] = []
    duplicates: list[dict[str, Any]] = []
    pending = sorted(new_records, key=lambda r: (
        r.get("global_classification") != "COMPLETE_REAL_VEHICLE",
        -int(r.get("triangle_count") or 0), str(r.get("source_id")), str(r.get("source_candidate_id")),
    ))
    for record in pending:
        sha = str(record.get("sha256") or "")
        duplicate_of = None
        reason = None
        if sha and sha in seen_sha:
            duplicate_of, reason = seen_sha[sha], "same_sha256"
        elif (str(record.get("source_id")), str(record.get("source_candidate_id"))) in seen_sources:
            duplicate_of, reason = "existing_or_canonical_source_candidate", "same_source_candidate"
        elif (str(record.get("source_id")), str(record.get("original_filename") or record.get("filename"))) in seen_files:
            duplicate_of, reason = "existing_or_canonical_file", "same_source_file"
        else:
            for other in previous + accepted:
                if geometry_duplicate(record, other):
                    duplicate_of, reason = str(other.get("vehicle_id") or "geometry_match"), "near_identical_geometry_and_identity"
                    break
        if duplicate_of:
            dup = {k: v for k, v in record.items() if not str(k).startswith("_")}
            dup["duplicate_of"] = duplicate_of
            dup["duplicate_reason"] = reason
            dup["duplicate_detected_in"] = "phase2"
            duplicates.append(dup)
            continue
        accepted.append(record)
        if sha:
            seen_sha[sha] = str(record.get("vehicle_id"))
        seen_sources.add((str(record.get("source_id")), str(record.get("source_candidate_id"))))
        seen_files.add((str(record.get("source_id")), str(record.get("original_filename") or record.get("filename"))))
    return accepted, duplicates, []


# --------------------------------------------------------------------------
# Record creation
# --------------------------------------------------------------------------
def make_record(glb_bytes: bytes, glb: Any, cand: dict[str, Any], staging_path: Path,
                release_tag: str, used_asset_ids: set[str], used_vehicle_ids: set[str],
                used_filenames: set[str], conversion_status: str) -> dict[str, Any]:
    sha = base.sha256_bytes(glb_bytes)
    size_bytes = len(glb_bytes)
    metrics = base.bbox_metrics(getattr(glb, "bounds_min", None), getattr(glb, "bounds_max", None))
    checks = strict_complete_checks(glb, metrics, size_bytes)
    strict_all = all_checks_true(checks)
    grade = quality_grade(glb, checks, strict_all)
    is_concept = bool(cand.get("is_concept"))
    is_real = bool(cand.get("is_real")) and not is_concept
    name = str(cand.get("source_name") or "")
    brand = str(cand.get("brand") or "Generic")
    model = str(cand.get("model") or name)
    year = cand.get("year")
    generation = cand.get("generation")
    variant = str(cand.get("variant") or generation or "UNSPECIFIED")
    body_type = v1.body_type_from_name(name + " " + model)
    if is_concept:
        primary = "CONCEPT_VEHICLE"
        category_folder, vehicle_category = "CONCEPT_VEHICLES", "Concept / fictional vehicle"
        body_style = base.classify_category("Generic", model, body_type, year, generation)[1]
    elif not is_real:
        primary = "GENERIC_VEHICLE"
        category_folder, vehicle_category = "GENERIC_VEHICLES", "Generic vehicle"
        body_style = base.classify_category("Generic", model, body_type, year, generation)[1]
    else:
        primary = "COMPLETE_REAL_VEHICLE" if strict_all else "PARTIAL_REAL_VEHICLE"
        category_folder, vehicle_category = base.classify_category(brand, model, body_type, year, generation)
        body_style = vehicle_category
    classifications = [primary]
    if is_real and glb.triangles <= v1.LOW_POLY_MAX_TRIANGLES:
        classifications.append("LOW_POLY_REAL_VEHICLE")
    if cand.get("source_id") in v1.GAME_READY_SOURCE_IDS:
        classifications.append("GAME_READY_VEHICLE")
    country = cand.get("country_hint")
    country_basis = "source_evidence" if country else "not_stated"
    if not country and is_real:
        country, country_basis = base.make_country(brand)
    source_short = base.lower_slug(cand.get("source_id")) or "source"
    cid = str(cand.get("source_candidate_id") or "asset")
    asset_id = "GLOBAL-" + base.slug(cand.get("source_id")) + "-" + base.slug(cid)
    if asset_id in used_asset_ids:
        asset_id += "-" + sha[:8].upper()
    vehicle_id = ("real-" if is_real else ("concept-" if is_concept else "generic-")) + source_short + "-" + base.lower_slug(cid)
    if vehicle_id in used_vehicle_ids:
        vehicle_id += "-" + sha[:8].lower()
    used_asset_ids.add(asset_id)
    used_vehicle_ids.add(vehicle_id)
    year_label = str(year) if year else "YEAR_UNKNOWN"
    filename = f"{base.slug(brand)}_{base.slug(model)}_{year_label}_{base.slug(variant)}.glb"
    if len(filename) > 180:
        filename = f"{base.slug(brand)}_{base.slug(model)[:90]}_{year_label}_{base.slug(variant)}.glb"
    if filename in used_filenames:
        filename = f"{Path(filename).stem}_{sha[:8].upper()}.glb"
    used_filenames.add(filename)
    licence = str(cand.get("licence") or "UNKNOWN")
    info = cand.get("licence_info") if isinstance(cand.get("licence_info"), dict) else unknown_license_info(licence)
    groups = availability_groups_for(licence, info)
    licence_group = license_group_for(info.get("license_id"), licence)
    record: dict[str, Any] = {
        "source_id": cand.get("source_id"), "source_repo": cand.get("source_repo"),
        "source_branch": cand.get("source_branch"), "source_candidate_id": cid,
        "source_name": name, "source_kind": cand.get("source_kind"),
        "vehicle_id": vehicle_id, "asset_id": asset_id,
        "coverage_id": base.lower_slug(f"{brand}-{model}" + (f"-{year}" if year else "")),
        "brand": brand, "model": model,
        "vehicle_name": f"{brand} {model} {year or ''}".strip(),
        "year": year, "model_year": year, "year_label": year_label,
        "model_years": cand.get("model_years") or (str(year) if year else None),
        "year_basis": cand.get("year_basis") or "not_stated",
        "generation": generation, "variant": variant, "body_type": body_type,
        "body_style": body_style, "vehicle_category": vehicle_category,
        "category_folder": category_folder,
        "country": country, "country_basis": country_basis,
        "markets": ["global"] + (["indonesia"] if "pack1" in str(cand.get("source_id")) else []),
        "source_url": cand.get("source_url"), "source_page": cand.get("source_page"),
        "download_url": cand.get("download_url"), "original_file": cand.get("original_file") or cand.get("file_path"),
        "original_filename": cand.get("original_filename") or Path(str(cand.get("file_path") or "")).name,
        "author": cand.get("author"), "credit": cand.get("credit"),
        "license": licence, "licence": licence, "license_id": info.get("license_id"),
        "licence_url": info.get("licence_url") or cand.get("licence_url"),
        "license_raw_text": info.get("license_raw_text") or cand.get("license_raw"),
        "commercial_use_allowed": info.get("commercial_use_allowed"),
        "redistribution_allowed": info.get("redistribution_allowed"),
        "attribution_required": info.get("attribution_required"),
        "share_alike_required": info.get("share_alike_required"),
        "license_group": licence_group, "strict_license_group": licence_group,
        "availability_groups": groups,
        "licence_evidence": cand.get("licence_evidence"),
        "licence_evidence_date": cand.get("licence_evidence_date") or now_iso()[:10],
        "classification": primary, "global_classification": primary,
        "classifications": classifications,
        "partial_reasons": [k for k, v in checks.items() if isinstance(v, bool) and not v] if is_real and not strict_all else [],
        "validation_status": "valid", "geometry_valid": True,
        "glb_errors": getattr(glb, "errors", []), "glb_warnings": getattr(glb, "warnings", [])[:30],
        "glb_report": {
            "valid": getattr(glb, "valid", False), "gltf_version": getattr(glb, "gltf_version", None),
            "generator": getattr(glb, "generator", None),
            "extensions_used": getattr(glb, "extensions_used", []),
            "extensions_required": getattr(glb, "extensions_required", []),
            "scenes": getattr(glb, "scenes", 0), "nodes": getattr(glb, "nodes", 0),
            "meshes": getattr(glb, "meshes", 0), "primitives": getattr(glb, "primitives", 0),
            "materials": getattr(glb, "materials", 0), "textures": getattr(glb, "textures", 0),
            "images": getattr(glb, "images", 0), "vertices": getattr(glb, "vertices", 0),
            "triangles": getattr(glb, "triangles", 0),
            "embedded_binary_chunk": getattr(glb, "embedded_binary_chunk", False),
        },
        "size_bytes": size_bytes, "sha256": sha, "vertex_count": getattr(glb, "vertices", 0),
        "triangle_count": getattr(glb, "triangles", 0), "mesh_count": getattr(glb, "meshes", 0),
        "primitive_count": getattr(glb, "primitives", 0), "node_count": getattr(glb, "nodes", 0),
        "material_count": getattr(glb, "materials", 0), "texture_count": getattr(glb, "textures", 0),
        "image_count": getattr(glb, "images", 0),
        "texture_available": bool(getattr(glb, "textures", 0) > 0 or getattr(glb, "images", 0) > 0),
        "mesh_names_sample": (getattr(glb, "parts", []) or [])[:40],
        "part_groups_present": base.detect_parts(getattr(glb, "parts", []) or []),
        "strict_complete_checks": checks, "complete_validation": {
            "applicable": bool(is_real), "all_checks_passed": bool(strict_all and is_real),
            "checks": checks, "note": "Complete is only claimed for real production vehicles after every strict geometry/part/texture check passes." if is_real
            else "Not a real production vehicle; strict Complete validation is not applicable.",
        },
        "quality_grade": grade, "visual_quality": visual_quality_summary(glb, checks, grade),
        "x_ray_ready": False,
        "x_ray_status": "not_ready: interior/mechanical parts are not separated in Phase 2",
        "bounding_box": metrics, "bounding_box_m": metrics["dimensions_m"],
        "conversion_status": conversion_status, "download_status": "downloaded",
        "model_verified": True, "real_production_vehicle": is_real,
        "authenticity_evidence": cand.get("authenticity_evidence"),
        "requires_before_x_ray": "Separate real interior, engine, gearbox, chassis, suspension, brakes, wheels, cooling, exhaust, battery/electrical and body meshes and record their rig evidence.",
        "storage": "github_release", "local_path": None, "repository_path": None,
        "release_asset_name": filename, "release_tag": release_tag,
        "asset_url": v1.RELEASE_PREFIX + urllib.parse.quote(release_tag) + "/" + urllib.parse.quote(filename),
        "expected_local_path": (Path("GLOBAL_VEHICLE_ASSETS") / category_folder / base.slug(brand)
                                / base.slug(model) / filename).as_posix(),
        "filename": filename, "thumbnail_url": cand.get("thumbnail_url"),
        "thumbnail_status": "source_thumbnail" if cand.get("thumbnail_url") else "not_available",
        "thumbnail_source": "upstream source thumbnail" if cand.get("thumbnail_url") else None,
        "metadata_path": None, "garage_detail_path": None,
        "asset_origin": "global_expansion_phase2", "publication_status": "acquired_release_asset",
        "_staging_glb": str(staging_path),
    }
    return record


# --------------------------------------------------------------------------
# Catalog with cache and rate-limit health
# --------------------------------------------------------------------------
def _fresh(timestamp: object, max_age_days: int = 7) -> bool:
    if not timestamp:
        return False
    try:
        parsed = datetime.strptime(str(timestamp), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return False
    return (datetime.now(timezone.utc) - parsed).total_seconds() <= max_age_days * 86400


def build_catalog_phase2(known: dict[str, tuple[str, str | None]], cache_path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Build the NHTSA vPIC catalog with a persistent cache, retries and 403 evidence.

    An HTTP 403 is recorded as a source-health error; cached entries are kept and
    are never treated as evidence that a model is missing.
    """
    cache_raw = load_json(cache_path)
    cache = cache_raw if isinstance(cache_raw, dict) else {}
    cache.setdefault("schema_version", "1.0")
    cache.setdefault("makes", [])
    cache.setdefault("models", {})
    errors: list[str] = []
    cache_hits = 0
    cache_misses = 0
    makes: list[str] = []
    if _fresh(cache.get("makes_fetched_at")) and cache.get("makes"):
        makes = [str(m) for m in cache.get("makes") or [] if m]
        cache_hits += 1
    else:
        makes_doc, makes_error = base.request_json(
            "https://vpic.nhtsa.dot.gov/api/vehicles/GetMakesForVehicleType/car?format=json")
        if isinstance(makes_doc, dict):
            makes = [str(x.get("MakeName") or "").strip() for x in (makes_doc.get("Results") or []) if x.get("MakeName")]
            cache["makes"] = makes
            cache["makes_fetched_at"] = now_iso()
            cache_misses += 1
        else:
            errors.append(f"NHTSA makes: {makes_error or 'no response'}")
            makes = [str(m) for m in cache.get("makes") or [] if m]
            if not makes:
                makes = list(v1.CURATED_MAKES.keys())
    model_cache = cache.setdefault("models", {})

    def get_models(make: str) -> tuple[str, list[str], str | None]:
        entry = model_cache.get(make) if isinstance(model_cache.get(make), dict) else None
        if entry and _fresh(entry.get("fetched_at")):
            return make, [str(x) for x in entry.get("models") or []], entry.get("error")
        url = "https://vpic.nhtsa.dot.gov/api/vehicles/GetModelsForMake/" + urllib.parse.quote(make) + "?format=json"
        data, error = base.request_json(url, max_bytes=2_000_000, timeout=30)
        if isinstance(data, dict):
            names = [str(x.get("Model_Name") or "").strip() for x in data.get("Results") or [] if x.get("Model_Name")]
            model_cache[make] = {"fetched_at": now_iso(), "models": names, "error": None}
            return make, names, None
        previous = [str(x) for x in (entry or {}).get("models") or []]
        model_cache[make] = {"fetched_at": (entry or {}).get("fetched_at") or now_iso(),
                             "models": previous, "error": error or "no response"}
        return make, previous, error or "no response"

    results: list[tuple[str, list[str], str | None]] = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(get_models, make): make for make in makes if make}
        for future in as_completed(futures):
            try:
                results.append(future.result())
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{futures[future]}: {exc}")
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
    for make, names, error in results:
        if error:
            errors.append(f"{make}: {error}")
        brand, _model_name, country, _is_real = v1.identify_vehicle(make, known)
        for model_name in names:
            add_entry(brand or make.title(), model_name, None, None, "Car", None, country, "nhtsa_vpic")
    cache["generated_on"] = now_iso()
    cache["source_errors"] = errors[:120]
    cache["cache_stats"] = {"hits": cache_hits, "misses": cache_misses,
                            "makes_cached": len(cache.get("makes") or []),
                            "model_cache_entries": len(model_cache)}
    write_json(cache_path, cache)
    meta = {
        "entries": len(entries), "nhtsa_makes": len(makes), "nhtsa_errors": errors[:60],
        "nhtsa_error_count": len(errors), "cache_stats": cache["cache_stats"],
        "sources": ["project_collection", "project_vehicles", "project_iran_vehicles", "nhtsa_vpic"],
        "http_403_observed": any("HTTP 403" in e for e in errors),
        "rate_limit_policy": "retries in base.request_json; cached makes/models retained; HTTP 403 recorded, never treated as missing coverage",
    }
    return list(entries.values()), meta
