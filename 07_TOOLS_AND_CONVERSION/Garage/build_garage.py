#!/usr/bin/env python3
"""Build the Phase 6.0 garage data: 16 configurations on one shared room.

Reads ``garage_spec.py`` (room, equipment library, designs), the generated GLBs
under ``data/garage_environments`` and ``ASSET_INDEX.json`` (the stored assets a
vehicle customization option may point at), and writes:

  data/garage/index.json                     room + the 16 configurations + counts
  data/garage/equipment.json                 the garage equipment library
  data/garage/customization.json             the 15 features and their option lists
  data/garage/vehicles/index.json            every vehicle the garage can load
  data/garage/vehicles/<asset_id>.json       that vehicle's separable parts and score
  data/garage_environments/base_room/.../metadata.json
  data/garage_environments/garage_equipment/<folder>/<id>/metadata.json
  data/garage_environments/<category>/<config_id>/{config.json,metadata.json}
  data/garage_environments/customization/<category>/<asset_id>/metadata.json
  data/garage_environments/vehicle_customization/{material_presets,configurations,compatibility}/

Every record states where it came from: the generated room and equipment are
``source_type: generated`` (modelled in this repository, accuracy class D), and
a customization option is a stored asset in the repository with its own licence,
SHA-256 and triangle count. Nothing is downloaded here and no asset is invented.

The builder is deterministic: a second run writes the same bytes, so the
workflow idempotence check sees no change.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "07_TOOLS_AND_CONVERSION" / "GLB_Optimization"))

import garage_spec as spec  # noqa: E402
from glb_parser import parse_glb, sha256_and_size, summarise  # noqa: E402

GENERATED_BY = "07_TOOLS_AND_CONVERSION/Garage/build_garage.py"
ENVIRONMENT_ROOT = ROOT / spec.GARAGE_ENVIRONMENT_ROOT
GARAGE_DATA = ROOT / "data" / "garage"
EQUIPMENT_TRIANGLES_NOTE = (
    "Triangle count read from the generated GLB accessors (mode-aware); the asset is modelled in "
    "this repository from boxes and cylinders, not scanned from real equipment."
)
MAX_OPTIONS_PER_CATEGORY = 24

SUBCATEGORY_FOLDER = {
    "oil_service": "oil_service",
    "electrical": "electrical",
    "mechanical": "mechanical",
    "tuning": "tuning",
    "lighting": "lighting",
    "furniture": "furniture",
}

# Roles are matched in this order, so "BodyHeadlights" is a headlight, not a body panel.
ROLE_PRIORITY = ["mirror", "roof", "glass", "wheel", "tire", "headlight", "taillight",
                 "interior", "bumper", "spoiler", "exhaust", "skirt", "body"]

# Words that disqualify a mesh from a role even though the role word appears.
ROLE_EXCLUDE: dict[str, list[str]] = {
    "glass": ["wiper", "gasket", "mirror"],
    "roof": ["panelcolor", "interiorroof"],
    "body": ["windshield", "window", "gasket"],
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


def json_sha256(data: Any) -> str:
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def round3(values: list[float]) -> list[float]:
    return [round(float(v), 3) for v in values]


def safe_name(asset_id: str) -> str:
    """An asset id as a folder or file name: no path separator can slip in."""
    return "".join(char if char not in '/\\:*?"<>|' else "_" for char in str(asset_id)).strip()


# ----------------------------------------------------------------------- assets
def room_shell_glb() -> Path:
    return ENVIRONMENT_ROOT / "base_room" / "garage_room_shell_v1" / "garage_room_shell_v1.glb"


def equipment_glb(equipment_id: str) -> Path:
    folder = SUBCATEGORY_FOLDER[spec.EQUIPMENT[equipment_id]["subcategory"]]
    return ENVIRONMENT_ROOT / "garage_equipment" / folder / equipment_id / f"{equipment_id}.glb"


def glb_report_for(path: Path) -> dict[str, Any] | None:
    """Parse a generated GLB with the repository's own parser, or None when absent."""
    if not path.is_file():
        return None
    report = parse_glb(path)
    summary = summarise(report)
    summary["bounds_min"] = round3(report.bounds_min) if report.bounds_min else None
    summary["bounds_max"] = round3(report.bounds_max) if report.bounds_max else None
    return summary


def room_metadata(room_report: dict[str, Any] | None) -> dict[str, Any]:
    path = room_shell_glb()
    low, high = spec.parts_bounds(spec.room_shell_parts())
    dimensions = spec.parts_dimensions(spec.room_shell_parts())
    meta = {
        "schema_version": "1.0",
        "asset_id": spec.ROOM["asset_id"],
        "name": spec.ROOM["name"],
        "category": "garage_room",
        "subcategory": "base_room",
        "source_type": "generated",
        "source_url": spec.ROOM["source_url"],
        "license": spec.ROOM["license"],
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/legalcode",
        "attribution_required": False,
        "dimensions_m": {"x": dimensions[0], "y": dimensions[1], "z": dimensions[2]},
        "triangle_count": room_report["triangles"] if room_report else None,
        "sha256": room_report["sha256"] if room_report else None,
        "file_size_bytes": room_report["size_bytes"] if room_report else None,
        "validation_status": room_report["validation"] if room_report else "glb_missing",
        "local_path": rel(path) if path.is_file() else None,
        "metadata_path": rel(path.parent / "metadata.json"),
        "part_names": [part["name"] for part in spec.room_shell_parts()],
        "part_centres_m": [{"name": part["name"], "centre_m": round3(part["pos"])}
                           for part in spec.room_shell_parts()],
        "material_roles": sorted({part["mat"] for part in spec.room_shell_parts()}),
        "pivot": {"basis": "every part is stored in its assembled position, so the GLB bounds are "
                           "the bounds of the whole room",
                  "part_centres_m": "each part's own centre is recorded in part_centres_m and in its "
                                    "node extras (part_centre_m)"},
        "accuracy_class": "D",
        "accuracy_notes": "Modelled in this repository from boxes in generate_garage_glbs.py: a "
                          "stand-in room shell at real scale (12 x 18 x 6 m interior), not a "
                          "measured building. The door openings are cut out of the wall geometry.",
        "glb_report": room_report,
    }
    return meta


def equipment_metadata(equipment_id: str, report: dict[str, Any] | None) -> dict[str, Any]:
    entry = spec.EQUIPMENT[equipment_id]
    path = equipment_glb(equipment_id)
    asset_id = "G3D-GARAGE-" + equipment_id.upper().replace("_", "-")
    return {
        "schema_version": "1.0",
        "asset_id": asset_id,
        "name": entry["name"],
        "category": "garage_equipment",
        "subcategory": entry["subcategory"],
        "source_type": "generated",
        "source_url": "07_TOOLS_AND_CONVERSION/Garage/generate_garage_glbs.py",
        "license": "CC0-1.0",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/legalcode",
        "attribution_required": False,
        "dimensions_m": entry["dimensions_m"],
        "footprint_m": entry["footprint_m"],
        "triangle_count": report["triangles"] if report else None,
        "triangle_count_note": EQUIPMENT_TRIANGLES_NOTE,
        "sha256": report["sha256"] if report else None,
        "file_size_bytes": report["size_bytes"] if report else None,
        "validation_status": report["validation"] if report else "glb_missing",
        "local_path": rel(path) if path.is_file() else None,
        "metadata_path": rel(path.parent / "metadata.json"),
        "part_names": [part["name"] for part in entry["parts"]],
        "part_centres_m": [{"name": part["name"], "centre_m": round3(part["pos"])}
                           for part in entry["parts"]],
        "material_roles": sorted({part["mat"] for part in entry["parts"]}),
        "bay_allowed": entry["bay_allowed"],
        "vehicle_support_height_m": entry.get("vehicle_support_height_m"),
        "pivot": {"basis": "every part is stored in its assembled position, so the GLB bounds are "
                           "the bounds of the whole item",
                  "part_centres_m": "each part's own centre is recorded in part_centres_m and in its "
                                    "node extras (part_centre_m)"},
        "accuracy_class": "D",
        "accuracy_notes": "Modelled in this repository from boxes and cylinders: a visual stand-in "
                          "for garage equipment at plausible real size, not a measured model, not "
                          "an OEM drawing and not a fitment claim.",
        "note": entry["note"],
        "glb_report": report,
    }


# ------------------------------------------------------------------- equipment
def build_equipment_records() -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    records: list[dict[str, Any]] = []
    by_id: dict[str, dict[str, Any]] = {}
    for equipment_id in sorted(spec.EQUIPMENT):
        entry = spec.EQUIPMENT[equipment_id]
        path = equipment_glb(equipment_id)
        report = glb_report_for(path)
        meta = equipment_metadata(equipment_id, report)
        write_json(path.parent / "metadata.json", meta)
        record = {
            "equipment_id": equipment_id,
            "asset_id": meta["asset_id"],
            "name": entry["name"],
            "subcategory": entry["subcategory"],
            "glb": rel(path) if path.is_file() else None,
            "metadata_path": meta["metadata_path"],
            "dimensions_m": entry["dimensions_m"],
            "footprint_m": entry["footprint_m"],
            "triangle_count": meta["triangle_count"],
            "sha256": meta["sha256"],
            "validation_status": meta["validation_status"],
            "bay_allowed": entry["bay_allowed"],
            "vehicle_support_height_m": entry.get("vehicle_support_height_m"),
            "material_roles": meta["material_roles"],
            "part_names": meta["part_names"],
            "note": entry["note"],
        }
        records.append(record)
        by_id[equipment_id] = record
    return records, by_id


# --------------------------------------------------------------------- designs
def build_design_records(room_record: dict[str, Any],
                         equipment_by_id: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    designs: list[dict[str, Any]] = []
    for design in spec.DESIGNS:
        placements: list[dict[str, Any]] = []
        furniture_ids = {item["equipment_id"] for item in design["furniture"]}
        for kind, items in (("equipment", design["equipment"]), ("furniture", design["furniture"])):
            for item in items:
                record = equipment_by_id[item["equipment_id"]]
                placements.append({
                    "equipment_id": item["equipment_id"],
                    "kind": "furniture" if item["equipment_id"] in furniture_ids else kind,
                    "glb": record["glb"],
                    "position_m": round3(item["position_m"]),
                    "rotation_y_deg": float(item["rotation_y_deg"]),
                    "wall": item["wall"],
                    "slot": item["slot"],
                })
        for batten in design["lighting"]["ceiling_battens"]:
            record = equipment_by_id[batten["equipment_id"]]
            placements.append({
                "equipment_id": batten["equipment_id"],
                "kind": "lighting",
                "glb": record["glb"],
                "position_m": round3(batten["position_m"]),
                "rotation_y_deg": float(batten["rotation_y_deg"]),
                "wall": batten["wall"],
                "slot": batten["slot"],
            })

        triangles = 0
        for placement in placements:
            record = equipment_by_id[placement["equipment_id"]]
            if isinstance(record["triangle_count"], int):
                triangles += record["triangle_count"]
        if isinstance(room_record["triangle_count"], int):
            triangles += room_record["triangle_count"]

        config = {
            "schema_version": "1.0",
            "config_id": design["config_id"],
            "name": design["name"],
            "category": design["category"],
            "category_name": design["category_name"],
            "design_index": design["design_index"],
            "room": {
                "room_id": spec.ROOM["room_id"],
                "glb": room_record["glb"],
                "width_m": spec.ROOM["width_m"],
                "length_m": spec.ROOM["length_m"],
                "height_m": spec.ROOM["height_m"],
                "coordinate_system": spec.ROOM["coordinate_system"],
                "vehicle_position": spec.ROOM["vehicle_position"],
                "camera": spec.ROOM["camera"],
            },
            "finish": design["finish"],
            "lighting": design["lighting"],
            "placements": placements,
            "notes": design["notes"],
        }
        folder = ENVIRONMENT_ROOT / spec.CATEGORY_META[design["category"]]["folder"] / design["config_id"]
        write_json(folder / "config.json", config)
        meta = {
            "schema_version": "1.0",
            "asset_id": design["asset_id"],
            "name": design["name"],
            "category": "garage_configuration",
            "subcategory": design["category"],
            "source_type": "generated",
            "source_url": "07_TOOLS_AND_CONVERSION/Garage/garage_spec.py",
            "license": "CC0-1.0",
            "license_url": "https://creativecommons.org/publicdomain/zero/1.0/legalcode",
            "attribution_required": False,
            "dimensions_m": {"x": spec.ROOM["width_m"], "y": spec.ROOM["height_m"],
                             "z": spec.ROOM["length_m"]},
            "triangle_count": triangles,
            "triangle_count_note": "Room shell plus the equipment and furniture this configuration "
                                   "places, summed from the generated GLB reports.",
            "sha256": json_sha256(config),
            "file_size_bytes": len((folder / "config.json").read_bytes()),
            "validation_status": "valid",
            "local_path": rel(folder / "config.json"),
            "config_path": rel(folder / "config.json"),
            "metadata_path": rel(folder / "metadata.json"),
            "room_id": spec.ROOM["room_id"],
            "room_asset_id": spec.ROOM["asset_id"],
            "placement_count": len(placements),
            "equipment_count": sum(1 for p in placements if p["kind"] == "equipment"),
            "furniture_count": sum(1 for p in placements if p["kind"] == "furniture"),
            "lighting_count": sum(1 for p in placements if p["kind"] == "lighting"),
            "accuracy_class": "D",
            "accuracy_notes": "A configuration record: the room shell is shared, and only the "
                              "finish, lighting, furniture and equipment placements differ.",
            "notes": design["notes"],
        }
        write_json(folder / "metadata.json", meta)
        designs.append({
            "config_id": design["config_id"],
            "name": design["name"],
            "category": design["category"],
            "category_name": design["category_name"],
            "design_index": design["design_index"],
            "config_path": meta["config_path"],
            "metadata_path": meta["metadata_path"],
            "room_id": spec.ROOM["room_id"],
            "triangle_count": triangles,
            "sha256": meta["sha256"],
            "placement_count": meta["placement_count"],
            "equipment_count": meta["equipment_count"],
            "furniture_count": meta["furniture_count"],
            "lighting_count": meta["lighting_count"],
        })
    return designs


# --------------------------------------------------------------- customization
def option_record(asset: dict[str, Any], library_category: str, feature_ids: list[str],
                  asset_meta: dict[str, Any] | None) -> dict[str, Any]:
    """A customization option that points at a stored asset (no binary is copied)."""
    dimensions = None
    dimensions_note = "No metric dimension is recorded for this asset."
    if isinstance(asset_meta, dict):
        units = asset_meta.get("units_and_dimensions") or {}
        documented = units.get("documented_dimensions_m")
        if isinstance(documented, dict) and documented.get("x"):
            dimensions = {"x": documented.get("x"), "y": documented.get("y"), "z": documented.get("z")}
            dimensions_note = str(units.get("note") or "dimensions as recorded in the asset metadata")
        elif "KHR_mesh_quantization" in ((asset_meta.get("compatibility") or {}).get("extensions_used") or []):
            dimensions_note = ("Accessor bounds are KHR_mesh_quantization integers, not metres; the "
                               "viewer measures the world size after loading the GLB.")
        else:
            low = (asset_meta.get("glb_report") or {}).get("bounds_min")
            high = (asset_meta.get("glb_report") or {}).get("bounds_max")
            if isinstance(low, list) and isinstance(high, list) and len(low) >= 3:
                dimensions = {"x": round(high[0] - low[0], 3), "y": round(high[1] - low[1], 3),
                              "z": round(high[2] - low[2], 3)}
                dimensions_note = "Bounds read from the stored GLB accessors; the viewer measures the real size after loading."
    return {
        "schema_version": "1.0",
        "asset_id": asset["asset_id"],
        "name": asset.get("component_name") or asset["asset_id"],
        "category": "customization_option",
        "subcategory": library_category,
        "source_type": "repository_asset",
        "source_url": asset.get("source_url"),
        "license": asset.get("license_type"),
        "attribution_required": asset.get("attribution_required"),
        "attribution_text": (asset_meta or {}).get("attribution_text"),
        "dimensions_m": dimensions,
        "dimensions_note": dimensions_note,
        "triangle_count": asset.get("polygon_count"),
        "sha256": asset.get("sha256"),
        "file_size_bytes": asset.get("file_size_bytes"),
        "validation_status": asset.get("validation_status") or "unknown",
        "local_path": asset.get("local_path"),
        "asset_url": asset.get("asset_url"),
        "download_status": asset.get("download_status"),
        "metadata_path": asset.get("metadata_path"),
        "accuracy_class": asset.get("accuracy_class"),
        "library_reference": {"asset_id": asset["asset_id"], "used_by_features": feature_ids},
    }


CUSTOMIZATION_CATEGORIES: dict[str, dict[str, Any]] = {
    "wheels": {"name": "Wheels", "feature": "wheel_replacement", "keywords": ["wheel rim", "rim"],
               "component_categories": ["Wheels_And_Tires"]},
    "tires": {"name": "Tyres", "feature": "tyre_replacement", "keywords": ["tire", "tyre"],
              "component_categories": ["Wheels_And_Tires"]},
    "spoilers": {"name": "Spoilers", "feature": "spoiler_installation",
                 "keywords": ["spoiler", "rear wing"], "component_categories": ["Exterior_Components"]},
    "bumpers": {"name": "Bumpers", "feature": "bumper_replacement", "keywords": ["bumper"],
                "component_categories": ["Exterior_Components"]},
    "body_kits": {"name": "Body kits", "feature": "body_kit_installation",
                  "keywords": ["side skirt", "mud flap"], "component_categories": ["Exterior_Components"]},
    "exhausts": {"name": "Exhausts", "feature": "exhaust_customization",
                 "keywords": ["exhaust", "muffler"], "component_categories": ["Exhaust_System"]},
    "headlights": {"name": "Headlights", "feature": "headlight_customization",
                   "keywords": ["headlight", "headlamp"], "component_categories": ["Exterior_Components"]},
    "taillights": {"name": "Taillights", "feature": "taillight_customization",
                   "keywords": ["taillight", "tail light"], "component_categories": ["Exterior_Components"]},
    "interior": {"name": "Interior", "feature": "interior_colour",
                 "keywords": ["seat", "dashboard", "steering wheel"],
                 "component_categories": ["Interior_Components"]},
}


def select_options(assets: list[dict[str, Any]], category: str) -> list[dict[str, Any]]:
    rule = CUSTOMIZATION_CATEGORIES[category]
    chosen: list[dict[str, Any]] = []
    for asset in assets:
        if asset.get("asset_type") != "component":
            continue
        if asset.get("component_category") not in rule["component_categories"]:
            continue
        if asset.get("download_status") != "downloaded":
            continue
        name = str(asset.get("component_name") or "").lower()
        if not any(keyword in name for keyword in rule["keywords"]):
            continue
        if category == "wheels" and "tire" in name and "rim" not in name:
            continue
        chosen.append(asset)
    chosen.sort(key=lambda a: (str(a.get("component_name") or ""), str(a["asset_id"])))
    return chosen[:MAX_OPTIONS_PER_CATEGORY]


def build_customization_options(assets: list[dict[str, Any]],
                                 asset_meta_cache: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    options: dict[str, list[dict[str, Any]]] = {}
    for category, rule in CUSTOMIZATION_CATEGORIES.items():
        records: list[dict[str, Any]] = []
        for asset in select_options(assets, category):
            meta = asset_meta_cache.get(asset["asset_id"])
            record = option_record(asset, category, [rule["feature"]], meta)
            folder = ENVIRONMENT_ROOT / "customization" / category / safe_name(asset["asset_id"])
            write_json(folder / "metadata.json", record)
            records.append({
                "asset_id": record["asset_id"],
                "name": record["name"],
                "feature": rule["feature"],
                "glb": record["local_path"],
                "asset_url": record["asset_url"],
                "download_status": record["download_status"],
                "triangle_count": record["triangle_count"],
                "license": record["license"],
                "dimensions_m": record["dimensions_m"],
                "metadata_path": record["metadata_path"],
            })
        options[category] = records
    return options


# ------------------------------------------------------------- vehicles & score
def classify_meshes(mesh_names: list[str]) -> dict[str, list[str]]:
    """Assign each named mesh to at most one role, from the name the GLB gives it."""
    roles: dict[str, list[str]] = {}
    for name in mesh_names:
        lowered = str(name).lower()
        for role in ROLE_PRIORITY:
            patterns = spec.ROLE_PATTERNS.get(role) or []
            if not any(pattern in lowered for pattern in patterns):
                continue
            if any(word in lowered for word in ROLE_EXCLUDE.get(role, [])):
                continue
            roles.setdefault(role, []).append(str(name))
            break
    return roles


def feature_assessment(roles: dict[str, list[str]]) -> dict[str, dict[str, Any]]:
    features: dict[str, dict[str, Any]] = {}
    for feature in spec.CUSTOMIZATION_FEATURES:
        role = feature["role"]
        targets = roles.get(role, [])
        note = feature["note"]
        if not targets and role == "tire" and roles.get("wheel"):
            # No vehicle GLB in the repository names a separate tyre mesh, so a
            # tyre replacement swaps the whole wheel mesh with a wheel-and-tyre set.
            targets = roles.get("wheel", [])
            note = ("This vehicle's GLB has no separate tyre mesh, so a tyre replacement swaps "
                    "the whole wheel mesh with the wheel-and-tyre set chosen from the library.")
        supported = bool(targets)
        if not supported:
            note = f"This vehicle's GLB has no separate {role} mesh, so the feature has no target yet."
        features[feature["feature_id"]] = {
            "feature_id": feature["feature_id"],
            "name": feature["name"],
            "method": feature["method"],
            "role": role,
            "group": feature["group"],
            "supported": supported,
            "targets": targets,
            "note": note,
        }
    return features


def compatibility_score(roles: dict[str, list[str]], asset: dict[str, Any]) -> dict[str, Any]:
    """A descriptive 0-100 customization compatibility score, with its breakdown."""
    parts: dict[str, int] = {
        "body_mesh_separate": 20 if roles.get("body") else 0,
        "roof_mesh_separate": 10 if roles.get("roof") else 0,
        "mirror_mesh_separate": 10 if roles.get("mirror") else 0,
        "glass_mesh_separate": 10 if roles.get("glass") else 0,
        "wheel_meshes_separate": 20 if roles.get("wheel") else 0,
        "headlights_separate": 5 if roles.get("headlight") else 0,
        "taillights_separate": 5 if roles.get("taillight") else 0,
        "interior_mesh_separate": 10 if roles.get("interior") else 0,
        "several_body_parts": 5 if len(roles.get("body", [])) >= 3 else 0,
        "commercial_use_permitted": 5 if asset.get("commercial_use_permitted") else 0,
    }
    total = sum(parts.values())
    return {
        "score": total,
        "maximum": 100,
        "scale": "0-100, higher means more of the vehicle's parts are independently selectable",
        "breakdown": parts,
        "note": "A descriptive customization compatibility score for this repository's garage app: it "
                "scores how many parts the GLB names and can therefore be edited or swapped. It is not a "
                "fitment, interchangeability or quality claim.",
    }


def build_vehicle_records(assets: list[dict[str, Any]],
                          asset_meta_cache: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    summaries: list[dict[str, Any]] = []
    documents: list[dict[str, Any]] = []
    for asset in assets:
        if asset.get("asset_type") != "complete_vehicle":
            continue
        if asset.get("download_status") != "downloaded" or not asset.get("local_path"):
            continue
        meta = asset_meta_cache.get(asset["asset_id"])
        if not isinstance(meta, dict):
            meta = {}
        report = meta.get("glb_report") or {}
        # The GLB itself is the evidence: its mesh names decide which parts can be
        # selected. The record in metadata.json is used only when the file is absent.
        glb_path = ROOT / str(asset["local_path"])
        mesh_names = report.get("mesh_names") or []
        mesh_count = report.get("meshes")
        gltf_nodes = report.get("nodes")
        if glb_path.is_file():
            parsed = parse_glb(glb_path)
            if parsed.valid:
                mesh_names = parsed.parts or mesh_names
                mesh_count = parsed.meshes
                gltf_nodes = parsed.nodes
        if not mesh_names:
            continue
        roles = classify_meshes(mesh_names)
        features = feature_assessment(roles)
        score = compatibility_score(roles, asset)
        supported = [key for key, value in features.items() if value["supported"]]
        document = {
            "schema_version": "1.0",
            "asset_id": asset["asset_id"],
            "name": meta.get("asset_name") or asset.get("component_name") or asset["asset_id"],
            "brand": asset.get("brand"),
            "vehicle_model": asset.get("vehicle_model"),
            "license": asset.get("license_type"),
            "commercial_use_permitted": asset.get("commercial_use_permitted"),
            "local_path": asset["local_path"],
            "asset_url": asset.get("asset_url"),
            "triangle_count": asset.get("polygon_count"),
            "mesh_count": mesh_count,
            "gltf_nodes": gltf_nodes,
            "accuracy_class": asset.get("accuracy_class"),
            "mesh_names": mesh_names,
            "roles": {role: names for role, names in sorted(roles.items())},
            "role_basis": "mesh names read from the stored GLB; a mesh is matched only by its own name",
            "features": features,
            "supported_feature_count": len(supported),
            "supported_features": supported,
            "compatibility_score": score,
        }
        write_json(GARAGE_DATA / "vehicles" / f"{safe_name(asset['asset_id'])}.json", document)
        documents.append(document)
        summaries.append({
            "asset_id": asset["asset_id"],
            "name": document["name"],
            "brand": document["brand"],
            "license": document["license"],
            "local_path": document["local_path"],
            "asset_url": document["asset_url"],
            "triangle_count": document["triangle_count"],
            "supported_feature_count": len(supported),
            "compatibility_score": score["score"],
            "detail_path": rel(GARAGE_DATA / "vehicles" / f"{safe_name(asset['asset_id'])}.json"),
        })
    summaries.sort(key=lambda row: (str(row["name"]), row["asset_id"]))
    return summaries, documents


# ---------------------------------------------------------------------- presets
PAINT_PRESETS = [
    {"preset_id": "paint_gloss_black", "name": "Gloss black", "colour": "#0b0b0d", "metalness": 0.2,
     "roughness": 0.2},
    {"preset_id": "paint_matte_black", "name": "Matte black", "colour": "#101216", "metalness": 0.0,
     "roughness": 0.85},
    {"preset_id": "paint_metallic_graphite", "name": "Metallic graphite", "colour": "#3a3f46",
     "metalness": 0.85, "roughness": 0.3},
    {"preset_id": "paint_metallic_silver", "name": "Metallic silver", "colour": "#b8bec6",
     "metalness": 0.9, "roughness": 0.25},
    {"preset_id": "paint_pearl_white", "name": "Pearl white", "colour": "#e9edf1", "metalness": 0.25,
     "roughness": 0.3},
    {"preset_id": "paint_racing_red", "name": "Racing red", "colour": "#c1121f", "metalness": 0.35,
     "roughness": 0.35},
    {"preset_id": "paint_midnight_blue", "name": "Midnight blue", "colour": "#12294d", "metalness": 0.7,
     "roughness": 0.3},
    {"preset_id": "paint_british_racing_green", "name": "Racing green", "colour": "#0f3d2e",
     "metalness": 0.5, "roughness": 0.35},
    {"preset_id": "paint_motorsport_yellow", "name": "Motorsport yellow", "colour": "#e0a80d",
     "metalness": 0.3, "roughness": 0.35},
    {"preset_id": "paint_gunmetal_bronze", "name": "Bronze", "colour": "#7a5c33", "metalness": 0.8,
     "roughness": 0.35},
]

PAINT_FINISHES = [
    {"finish_id": "metallic", "name": "Metallic", "metalness": 0.9, "roughness": 0.25},
    {"finish_id": "satin", "name": "Satin", "metalness": 0.45, "roughness": 0.45},
    {"finish_id": "matte", "name": "Matte", "metalness": 0.05, "roughness": 0.85},
]

TINT_LEVELS = [
    {"tint_id": "tint_none", "name": "No tint", "colour": "#cfe2ef", "opacity": 0.35},
    {"tint_id": "tint_light", "name": "Light tint", "colour": "#7f9fb4", "opacity": 0.45},
    {"tint_id": "tint_medium", "name": "Medium tint", "colour": "#3f5566", "opacity": 0.6},
    {"tint_id": "tint_limo", "name": "Limo tint", "colour": "#10161c", "opacity": 0.82},
]

LIGHT_PRESETS = [
    {"light_id": "light_warm_white", "name": "Warm white", "colour": "#ffe4b8"},
    {"light_id": "light_white", "name": "White", "colour": "#f4f7ff"},
    {"light_id": "light_ice_blue", "name": "Ice blue", "colour": "#bfe4ff"},
    {"light_id": "light_amber", "name": "Amber", "colour": "#ffb347"},
    {"light_id": "light_red", "name": "Red", "colour": "#ff3b3b"},
    {"light_id": "light_violet", "name": "Violet", "colour": "#b388ff"},
]

INTERIOR_PRESETS = [
    {"preset_id": "interior_black", "name": "Black leather", "colour": "#14151a"},
    {"preset_id": "interior_tan", "name": "Tan leather", "colour": "#a8642c"},
    {"preset_id": "interior_grey", "name": "Grey cloth", "colour": "#5d646b"},
    {"preset_id": "interior_red", "name": "Red alcantara", "colour": "#7f1d24"},
    {"preset_id": "interior_cream", "name": "Cream", "colour": "#d8cdb8"},
]


def build_presets(vehicle_documents: list[dict[str, Any]]) -> dict[str, Any]:
    folder = ENVIRONMENT_ROOT / "vehicle_customization" / "material_presets"
    document = {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "note": "Material presets the garage app applies to a vehicle's named part materials. A preset "
                "is a colour and a finish for a part the vehicle's GLB already has; it never replaces a "
                "part.",
        "paint_colours": PAINT_PRESETS,
        "paint_finishes": PAINT_FINISHES,
        "window_tints": TINT_LEVELS,
        "light_colours": LIGHT_PRESETS,
        "interior_colours": INTERIOR_PRESETS,
    }
    write_json(folder / "presets.json", document)
    write_json(folder / "metadata.json", {
        "schema_version": "1.0",
        "asset_id": "G3D-GARAGE-MATERIAL-PRESETS",
        "name": "Vehicle customization material presets",
        "category": "vehicle_customization",
        "subcategory": "material_presets",
        "source_type": "generated",
        "source_url": "07_TOOLS_AND_CONVERSION/Garage/build_garage.py",
        "license": "CC0-1.0",
        "dimensions_m": None,
        "triangle_count": 0,
        "sha256": json_sha256(document),
        "validation_status": "valid",
        "local_path": rel(folder / "presets.json"),
        "metadata_path": rel(folder / "metadata.json"),
        "counts": {
            "paint_colours": len(PAINT_PRESETS), "paint_finishes": len(PAINT_FINISHES),
            "window_tints": len(TINT_LEVELS), "light_colours": len(LIGHT_PRESETS),
            "interior_colours": len(INTERIOR_PRESETS),
        },
        "note": "A data file, not a 3D model: no geometry, no GLB.",
    })

    # Starter saved builds: real vehicle asset ids, real configuration ids, real
    # preset ids. The app can load one, edit it and save its own.
    starter: list[dict[str, Any]] = []
    by_score = sorted(vehicle_documents, key=lambda d: (-d["compatibility_score"]["score"], d["asset_id"]))
    configs = spec.DESIGNS
    for index, vehicle in enumerate(by_score[:4]):
        design = configs[index % len(configs)]
        starter.append({
            "build_id": f"STARTER-BUILD-{index + 1:02d}",
            "name": f"Starter build {index + 1}",
            "vehicle_asset_id": vehicle["asset_id"],
            "vehicle_name": vehicle["name"],
            "config_id": design["config_id"],
            "config_name": design["name"],
            "paint": {"colour": PAINT_PRESETS[index % len(PAINT_PRESETS)]["colour"],
                      "finish": PAINT_FINISHES[index % len(PAINT_FINISHES)]["finish_id"]},
            "window_tint": TINT_LEVELS[index % len(TINT_LEVELS)]["tint_id"],
            "interior": INTERIOR_PRESETS[index % len(INTERIOR_PRESETS)]["preset_id"],
            "components": {},
            "suspension_height_m": 0.0,
            "note": "A starter build: every id names a real vehicle, configuration and preset that "
                    "exists in this repository. Nothing is claimed about fitment.",
        })
    builds_folder = ENVIRONMENT_ROOT / "vehicle_customization" / "configurations"
    write_json(builds_folder / "presets.json", {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "note": "Starter saved builds. A saved build stores only the choices above; the app rebuilds the "
                "vehicle from its GLB and the named component GLBs when it is opened.",
        "builds": starter,
    })
    return document


def build_compatibility_index(vehicle_documents: list[dict[str, Any]]) -> None:
    """Per-vehicle customization compatibility scores, in their own folder."""
    folder = ENVIRONMENT_ROOT / "vehicle_customization" / "compatibility"
    rows = []
    for document in sorted(vehicle_documents, key=lambda d: (-d["compatibility_score"]["score"],
                                                             d["asset_id"])):
        rows.append({
            "asset_id": document["asset_id"],
            "name": document["name"],
            "score": document["compatibility_score"]["score"],
            "maximum": document["compatibility_score"]["maximum"],
            "supported_feature_count": document["supported_feature_count"],
            "supported_features": document["supported_features"],
            "roles": sorted((document.get("roles") or {}).keys()),
            "breakdown": document["compatibility_score"]["breakdown"],
        })
    document = {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "note": "The customization compatibility score of every vehicle the garage can load. A score "
                "describes how many of the vehicle's parts are independently selectable in its GLB: "
                "it is not a fitment, interchangeability or quality claim.",
        "count": len(rows),
        "maximum": 100,
        "vehicles": rows,
    }
    write_json(folder / "index.json", document)
    write_json(folder / "metadata.json", {
        "schema_version": "1.0",
        "asset_id": "G3D-GARAGE-CUSTOMIZATION-COMPATIBILITY",
        "name": "Vehicle customization compatibility index",
        "category": "vehicle_customization",
        "subcategory": "compatibility",
        "source_type": "generated",
        "source_url": "07_TOOLS_AND_CONVERSION/Garage/build_garage.py",
        "license": "CC0-1.0",
        "dimensions_m": None,
        "triangle_count": 0,
        "sha256": json_sha256(document),
        "validation_status": "valid",
        "local_path": rel(folder / "index.json"),
        "metadata_path": rel(folder / "metadata.json"),
        "note": "A data file, not a 3D model: the compatibility score of every listed vehicle.",
    })


# ------------------------------------------------------------------ index files
def build_index(room_record: dict[str, Any], equipment_records: list[dict[str, Any]],
                design_records: list[dict[str, Any]], vehicle_summaries: list[dict[str, Any]],
                options: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    counts = {
        "categories": len(spec.CATEGORY_META),
        "designs": len(design_records),
        "designs_per_category": {key: sum(1 for d in design_records if d["category"] == key)
                                 for key in spec.CATEGORY_META},
        "room_architectures": 1,
        "equipment_assets": len(equipment_records),
        "equipment_by_subcategory": {},
        "customization_features": len(spec.CUSTOMIZATION_FEATURES),
        "customization_options": {key: len(value) for key, value in options.items()},
        "vehicles": len(vehicle_summaries),
    }
    for record in equipment_records:
        counts["equipment_by_subcategory"][record["subcategory"]] = \
            counts["equipment_by_subcategory"].get(record["subcategory"], 0) + 1
    return {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "note": "Phase 6.0 garage: one standardised room architecture (12 x 18 x 6 m, Y-up, origin on "
                "the floor at the room centre) and 16 configurations that differ only in finish, "
                "lighting, furniture and equipment. The room shell and the equipment are modelled in "
                "this repository (accuracy class D); a customization option points at a stored asset.",
        "room": {
            "room_id": spec.ROOM["room_id"],
            "asset_id": spec.ROOM["asset_id"],
            "name": spec.ROOM["name"],
            "glb": room_record["glb"],
            "metadata_path": room_record["metadata_path"],
            "width_m": spec.ROOM["width_m"],
            "length_m": spec.ROOM["length_m"],
            "height_m": spec.ROOM["height_m"],
            "floor_dimensions_m": spec.ROOM["floor_dimensions_m"],
            "wall_dimensions_m": spec.ROOM["wall_dimensions_m"],
            "ceiling": spec.ROOM["ceiling"],
            "interior_bounds_m": spec.ROOM["interior_bounds_m"],
            "vehicle_entrance": spec.ROOM["vehicle_entrance"],
            "main_entrance": spec.ROOM["main_entrance"],
            "coordinate_system": spec.ROOM["coordinate_system"],
            "vehicle_position": spec.ROOM["vehicle_position"],
            "vehicle_bay": spec.ROOM["vehicle_bay"],
            "camera": spec.ROOM["camera"],
            "wall_slots": spec.ROOM["wall_slots"],
            "ceiling_light_positions_m": spec.ROOM["ceiling_light_positions_m"],
            "material_roles": {"room": spec.ROOM_TINT_ROLES, "equipment": spec.EQUIPMENT_TINT_ROLES},
            "license": spec.ROOM["license"],
        },
        "categories": [{"category": key, "name": value["name"], "folder": value["folder"],
                        "purpose": value["purpose"]} for key, value in spec.CATEGORY_META.items()],
        "designs": design_records,
        "counts": counts,
        "files": {
            "equipment": "data/garage/equipment.json",
            "customization": "data/garage/customization.json",
            "vehicles": "data/garage/vehicles/index.json",
            "validation": "data/garage/validation.json",
        },
    }


def build_equipment_file(equipment_records: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "note": "The garage equipment library: every entry is a generated GLB stored in this repository, "
                "with its own metadata.json, triangle count and SHA-256. Accuracy class D: a visual "
                "stand-in, not a measured model.",
        "count": len(equipment_records),
        "equipment": equipment_records,
    }


def build_customization_file(options: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "note": "The 15 customization features and the components each one can load. A recolour or "
                "material feature edits a material of a mesh the vehicle already has; a component_swap or "
                "component_add feature loads a real GLB from data/garage_environments/customization/. "
                "A library part is not claimed to fit any particular vehicle.",
        "features": spec.CUSTOMIZATION_FEATURES,
        "libraries": [
            {"category": key, "name": value["name"], "feature": value["feature"],
             "count": len(options.get(key, [])), "options": options.get(key, [])}
            for key, value in CUSTOMIZATION_CATEGORIES.items()
        ],
    }


def main() -> int:
    index = load_json(ROOT / "ASSET_INDEX.json")
    if not isinstance(index, dict):
        print("cannot read ASSET_INDEX.json", file=sys.stderr)
        return 1
    assets = index.get("assets") or []

    room_report = glb_report_for(room_shell_glb())
    room_meta = room_metadata(room_report)
    write_json(room_shell_glb().parent / "metadata.json", room_meta)
    room_record = {
        "asset_id": room_meta["asset_id"],
        "glb": room_meta["local_path"],
        "metadata_path": room_meta["metadata_path"],
        "triangle_count": room_meta["triangle_count"],
        "validation_status": room_meta["validation_status"],
        "sha256": room_meta["sha256"],
    }

    equipment_records, equipment_by_id = build_equipment_records()
    design_records = build_design_records(room_record, equipment_by_id)

    # Per-asset metadata is read only for the assets this build actually needs.
    needed: set[str] = set()
    for category in CUSTOMIZATION_CATEGORIES:
        for asset in select_options(assets, category):
            needed.add(asset["asset_id"])
    for asset in assets:
        if asset.get("asset_type") == "complete_vehicle" and asset.get("local_path"):
            needed.add(asset["asset_id"])
    asset_meta_cache: dict[str, Any] = {}
    for asset in assets:
        if asset["asset_id"] not in needed:
            continue
        meta_path = asset.get("metadata_path")
        if meta_path:
            asset_meta_cache[asset["asset_id"]] = load_json(ROOT / str(meta_path))

    options = build_customization_options(assets, asset_meta_cache)
    vehicle_summaries, vehicle_documents = build_vehicle_records(assets, asset_meta_cache)
    write_json(GARAGE_DATA / "vehicles" / "index.json", {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "note": "Every vehicle the garage can load: a complete-vehicle GLB stored in the git tree. Each "
                "record lists the separable parts its GLB names and the customization features those "
                "parts allow, read from the vehicle's own detail file.",
        "count": len(vehicle_summaries),
        "vehicles": vehicle_summaries,
    })
    build_presets(vehicle_documents)
    build_compatibility_index(vehicle_documents)

    write_json(GARAGE_DATA / "equipment.json", build_equipment_file(equipment_records))
    write_json(GARAGE_DATA / "customization.json", build_customization_file(options))
    write_json(GARAGE_DATA / "index.json",
               build_index(room_record, equipment_records, design_records, vehicle_summaries, options))

    print(f"garage data: {len(design_records)} configurations, {len(equipment_records)} equipment assets, "
          f"{len(vehicle_summaries)} vehicles, "
          f"{sum(len(v) for v in options.values())} customization options")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
