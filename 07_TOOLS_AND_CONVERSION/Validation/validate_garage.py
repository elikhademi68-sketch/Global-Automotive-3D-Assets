#!/usr/bin/env python3
"""Validate the Phase 6.0 garage module and write its validation report.

Checks, using only the standard library and the repository's own GLB parser:

  * the one room architecture: all 16 configurations use the same room id, the
    same GLB and the same width, length, height, entrance and coordinate system;
  * 4 categories x 4 designs, each design naming only equipment that exists in
    the library, and every placement standing inside the room;
  * a wall placement is flush with its wall and no two wall placements overlap,
    and a vehicle-bay placement is inside the bay and marked bay_allowed;
  * every generated GLB parses, its SHA-256 and triangle count match its
    metadata, and its bounds match the dimensions the metadata records;
  * every metadata.json carries the fields the garage directory defines;
  * every customization option points at a stored asset in ASSET_INDEX.json
    with the same SHA-256 and a licence;
  * every vehicle record agrees with its own roles: a feature is supported only
    when a mesh of that role exists, and the compatibility score is the sum of
    its breakdown.

Exit code 1 when any check fails. Writes data/garage/validation.json and
reports/phase6/GARAGE_VALIDATION.md.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "07_TOOLS_AND_CONVERSION" / "Garage"))
sys.path.insert(0, str(ROOT / "07_TOOLS_AND_CONVERSION" / "GLB_Optimization"))

import garage_spec as spec  # noqa: E402
from glb_parser import parse_glb  # noqa: E402

GENERATED_BY = "07_TOOLS_AND_CONVERSION/Validation/validate_garage.py"
ENVIRONMENT_ROOT = ROOT / spec.GARAGE_ENVIRONMENT_ROOT
GARAGE_DATA = ROOT / "data" / "garage"
ACQUIRED_DATA = GARAGE_DATA / "acquired"
OUT_PATH = GARAGE_DATA / "validation.json"
REPORT_PATH = ROOT / "reports" / "phase6" / "GARAGE_VALIDATION.md"
TOLERANCE_M = 0.011
OVERLAP_TOLERANCE_M = 0.05

REQUIRED_ASSET_FIELDS = ["asset_id", "name", "category", "source_url", "license",
                         "dimensions_m", "triangle_count", "sha256", "validation_status"]
REQUIRED_ROOM_KEYS = ["width_m", "length_m", "height_m", "vehicle_entrance", "main_entrance",
                      "coordinate_system", "camera", "vehicle_position"]


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, message: str) -> None:
        self.errors.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def world_aabb(low: list[float], high: list[float], rotation_deg: float,
               position: list[float]) -> tuple[list[float], list[float]]:
    """World-space AABB of a part-bounds box rotated about Y and then translated."""
    angle = rotation_deg % 360.0
    if abs(angle - 180.0) < 1e-6:
        xs = [position[0] - high[0], position[0] - low[0]]
        zs = [position[2] - high[2], position[2] - low[2]]
    elif abs(angle - 90.0) < 1e-6:
        xs = [position[0] + low[2], position[0] + high[2]]
        zs = [position[2] - high[0], position[2] - low[0]]
    elif abs(angle - 270.0) < 1e-6:
        xs = [position[0] - high[2], position[0] - low[2]]
        zs = [position[2] + low[0], position[2] + high[0]]
    else:
        xs = [position[0] + low[0], position[0] + high[0]]
        zs = [position[2] + low[2], position[2] + high[2]]
    ys = [position[1] + low[1], position[1] + high[1]]
    return [min(xs), min(ys), min(zs)], [max(xs), max(ys), max(zs)]


def boxes_overlap(a: tuple[list[float], list[float]], b: tuple[list[float], list[float]]) -> bool:
    """True when two world AABBs really intersect: all three axes have to overlap."""
    for axis in (0, 1, 2):
        if (a[1][axis] <= b[0][axis] + OVERLAP_TOLERANCE_M
                or b[1][axis] <= a[0][axis] + OVERLAP_TOLERANCE_M):
            return False
    return True


def check_asset_metadata(path: Path, report: Report, label: str) -> dict[str, Any] | None:
    meta = load_json(path)
    if not isinstance(meta, dict):
        report.error(f"{label}: cannot read {rel(path)}")
        return None
    for field in REQUIRED_ASSET_FIELDS:
        if field not in meta:
            report.error(f"{label}: metadata.json is missing '{field}'")
    if meta.get("validation_status") not in ("valid", "valid_with_warnings"):
        report.error(f"{label}: validation_status is {meta.get('validation_status')!r}")
    if not str(meta.get("license") or "").strip():
        report.error(f"{label}: metadata.json records no licence")
    return meta


def check_glb(glb_path: Path, meta: dict[str, Any], report: Report,
              label: str) -> dict[str, Any] | None:
    if not glb_path.is_file():
        report.error(f"{label}: GLB is missing at {rel(glb_path)}")
        return None
    parsed = parse_glb(glb_path)
    if not parsed.valid:
        report.error(f"{label}: GLB parse errors: {'; '.join(parsed.errors)}")
        return None
    if meta.get("sha256") != parsed.sha256:
        report.error(f"{label}: metadata sha256 does not match the GLB")
    if meta.get("triangle_count") != parsed.triangles:
        report.error(f"{label}: metadata triangle_count {meta.get('triangle_count')} "
                     f"!= GLB triangles {parsed.triangles}")
    if meta.get("file_size_bytes") not in (None, parsed.size_bytes):
        report.error(f"{label}: metadata file_size_bytes does not match the GLB")
    return {"triangles": parsed.triangles, "sha256": parsed.sha256, "size_bytes": parsed.size_bytes,
            "nodes": parsed.nodes, "meshes": parsed.meshes, "materials": parsed.materials}


def _mat_mul(a: list[float], b: list[float]) -> list[float]:
    """Multiply two row-major 4x4 matrices."""
    return [sum(a[r * 4 + k] * b[k * 4 + c] for k in range(4)) for r in range(4) for c in range(4)]


def _node_matrix(node: dict[str, Any]) -> list[float]:
    """The local transform of a glTF node as a row-major 4x4 matrix (T * R * S or matrix)."""
    matrix = node.get("matrix")
    if isinstance(matrix, list) and len(matrix) == 16:
        values = [float(v) for v in matrix]  # glTF stores a column-major matrix
        return [values[c * 4 + r] for r in range(4) for c in range(4)]
    tx, ty, tz = (float(v) for v in (node.get("translation") or [0.0, 0.0, 0.0]))
    x, y, z, w = (float(v) for v in (node.get("rotation") or [0.0, 0.0, 0.0, 1.0]))
    sx, sy, sz = (float(v) for v in (node.get("scale") or [1.0, 1.0, 1.0]))
    norm = x * x + y * y + z * z + w * w
    if norm == 0.0:
        x, y, z, w = 0.0, 0.0, 0.0, 1.0
    else:
        s = 2.0 / norm
        xx, yy, zz = x * x * s, y * y * s, z * z * s
        xy, xz, yz = x * y * s, x * z * s, y * z * s
        wx, wy, wz = w * x * s, w * y * s, w * z * s
        r = [
            1.0 - (yy + zz), xy - wz, xz + wy,
            xy + wz, 1.0 - (xx + zz), yz - wx,
            xz - wy, yz + wx, 1.0 - (xx + yy),
        ]
        return [
            r[0] * sx, r[1] * sy, r[2] * sz, tx,
            r[3] * sx, r[4] * sy, r[5] * sz, ty,
            r[6] * sx, r[7] * sy, r[8] * sz, tz,
            0.0, 0.0, 0.0, 1.0,
        ]


def world_bounds(glb_path: Path) -> tuple[list[float], list[float]] | None:
    """Conservative world-space AABB of a GLB: every POSITION box through its node chain.

    Each POSITION accessor's min/max is the local box of its mesh. Every node
    transform (translation, quaternion rotation, scale or a 4x4 matrix, and nested
    children multiplied down the parent chain) is applied to the 8 corners of that
    box and the axis-aligned bounds of the transformed corners are taken. For an
    affine transform the AABB of the 8 transformed corners is the exact AABB of the
    rotated box, so it bounds the mesh conservatively (the mesh is inside its box)
    and never under-reports it. Scene roots are walked when a scene exists; a node
    outside every scene is not part of the rendered asset. Returns None when no
    POSITION accessor carries min/max.
    """
    import json as _json
    import struct as _struct

    try:
        data = glb_path.read_bytes()
        if data[:4] != b"glTF":
            return None
        length, chunk_type = _struct.unpack_from("<II", data, 12)
        if chunk_type != 0x4E4F534A:
            return None
        gltf = _json.loads(data[20:20 + length].decode("utf-8").rstrip("\x00 "))
    except Exception:  # noqa: BLE001
        return None
    accessors = gltf.get("accessors") or []
    meshes = gltf.get("meshes") or []
    nodes = gltf.get("nodes") or []
    low = [float("inf")] * 3
    high = [float("-inf")] * 3
    found = False
    identity = [1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0]
    visited: set[int] = set()

    def walk(index: int, parent_matrix: list[float]) -> None:
        nonlocal found
        if not (0 <= index < len(nodes)) or index in visited:
            return
        visited.add(index)
        node = nodes[index]
        world = _mat_mul(parent_matrix, _node_matrix(node))
        mesh_index = node.get("mesh")
        if isinstance(mesh_index, int) and 0 <= mesh_index < len(meshes):
            for primitive in meshes[mesh_index].get("primitives") or []:
                accessor_index = (primitive.get("attributes") or {}).get("POSITION")
                if not isinstance(accessor_index, int) or not (0 <= accessor_index < len(accessors)):
                    continue
                accessor = accessors[accessor_index]
                if "min" not in accessor or "max" not in accessor:
                    continue
                for corner in range(8):
                    local = [
                        float(accessor["max"][axis]) if corner & (1 << axis) else float(accessor["min"][axis])
                        for axis in range(3)
                    ]
                    point = [
                        world[row * 4] * local[0] + world[row * 4 + 1] * local[1]
                        + world[row * 4 + 2] * local[2] + world[row * 4 + 3]
                        for row in range(3)
                    ]
                    for axis in range(3):
                        low[axis] = min(low[axis], point[axis])
                        high[axis] = max(high[axis], point[axis])
                found = True
        for child in node.get("children") or []:
            if isinstance(child, int):
                walk(child, world)

    roots: list[int] = []
    scenes = gltf.get("scenes") or []
    if scenes:
        for scene in scenes:
            for index in scene.get("nodes") or []:
                if isinstance(index, int):
                    roots.append(index)
    else:
        children = {c for node in nodes for c in (node.get("children") or []) if isinstance(c, int)}
        roots = [i for i in range(len(nodes)) if i not in children]
    for root in roots:
        walk(root, identity)
    return (low, high) if found else None


def check_room(report: Report, index: dict[str, Any]) -> dict[str, Any]:
    room = index.get("room") or {}
    for key in REQUIRED_ROOM_KEYS:
        if key not in room:
            report.error(f"data/garage/index.json: room is missing '{key}'")
    expected = spec.ROOM
    for key in ("width_m", "length_m", "height_m", "room_id"):
        if room.get(key) != expected.get(key):
            report.error(f"room {key} is {room.get(key)!r}, expected {expected.get(key)!r}")
    entrance = room.get("vehicle_entrance") or {}
    if entrance.get("clearance_m") != spec.VEHICLE_DOOR_HEIGHT_M:
        report.error("the vehicle entrance clearance does not match the room spec")
    if (entrance.get("width_m") or 0) < 2.5:
        report.error("the vehicle entrance is narrower than 2.5 m")

    room_meta_path = room.get("metadata_path")
    if not room_meta_path:
        report.error("the room has no metadata path")
        return {"room": room, "meta": None}
    meta = check_asset_metadata(ROOT / room_meta_path, report, room.get("asset_id") or "room")
    if meta is None:
        return {"room": room, "meta": None}
    glb_rel = room.get("glb")
    if not glb_rel:
        report.error("the room has no GLB path")
        return {"room": room, "meta": meta}
    glb = check_glb(ROOT / glb_rel, meta, report, room.get("asset_id") or "room")
    if glb is None:
        return {"room": room, "meta": meta}

    # The assembled GLB bounds (every node transform applied: a part pivots on
    # its own centre and its node translation places it) must match the shell.
    parsed = parse_glb(ROOT / glb_rel)
    expected_low = [-(spec.ROOM_WIDTH_M / 2 + spec.WALL_THICKNESS_M), -spec.FLOOR_THICKNESS_M,
                    -(spec.ROOM_LENGTH_M / 2 + spec.WALL_THICKNESS_M)]
    expected_high = [spec.ROOM_WIDTH_M / 2 + spec.WALL_THICKNESS_M,
                     spec.ROOM_HEIGHT_M + spec.CEILING_THICKNESS_M,
                     spec.ROOM_LENGTH_M / 2 + spec.WALL_THICKNESS_M]
    bounds = world_bounds(ROOT / glb_rel)
    if bounds is None:
        report.error("room shell: the assembled world bounds cannot be read from the GLB")
    else:
        low_world, high_world = bounds
        for axis, key in enumerate(("x", "y", "z")):
            if abs(low_world[axis] - expected_low[axis]) > 0.05:
                report.error(f"room shell {key} min is {low_world[axis]:.3f} m, "
                             f"expected {expected_low[axis]:.3f} m")
            if abs(high_world[axis] - expected_high[axis]) > 0.05:
                report.error(f"room shell {key} max is {high_world[axis]:.3f} m, "
                             f"expected {expected_high[axis]:.3f} m")
    names = set(parsed.parts or [])
    for needed in ("Floor", "Ceiling", "Wall_Back_Lower", "Wall_Back_Upper", "Wall_Left_Lower",
                   "Wall_Right_Upper_A", "Vehicle_Door_Shutter", "Main_Door_Leaf"):
        if needed not in names:
            report.error(f"room shell GLB has no part named {needed}")
    return {"room": room, "meta": meta, "glb": glb}


def check_equipment(report: Report, equipment_doc: dict[str, Any]) -> dict[str, dict[str, Any]]:
    records = equipment_doc.get("equipment") or []
    if len(records) != len(spec.EQUIPMENT):
        report.error(f"equipment library has {len(records)} entries, "
                     f"the spec defines {len(spec.EQUIPMENT)}")
    by_id: dict[str, dict[str, Any]] = {}
    for record in records:
        equipment_id = str(record.get("equipment_id") or "")
        by_id[equipment_id] = record
        if equipment_id not in spec.EQUIPMENT:
            report.error(f"equipment '{equipment_id}' is not defined in garage_spec.py")
            continue
        meta_path = record.get("metadata_path")
        if not meta_path:
            report.error(f"{equipment_id}: no metadata_path")
            continue
        meta = check_asset_metadata(ROOT / meta_path, report, equipment_id)
        if meta is None:
            continue
        glb_rel = record.get("glb")
        if not glb_rel:
            report.error(f"{equipment_id}: no GLB recorded")
            continue
        glb = check_glb(ROOT / glb_rel, meta, report, equipment_id)
        if glb is None:
            continue

        # The metadata dimensions must agree with the spec's own part bounds.
        expected = spec.EQUIPMENT[equipment_id]["dimensions_m"]
        recorded = meta.get("dimensions_m") or {}
        for axis, key in enumerate(("x", "y", "z")):
            if abs(float(recorded.get(key) or 0.0) - float(expected[key])) > 0.01:
                report.error(f"{equipment_id}: metadata dimension {key} does not match the spec")
        # ... and the GLB must carry that geometry in the assembled position:
        # every part pivots on its own centre and its node translation places it.
        entry_spec = spec.EQUIPMENT[equipment_id]
        parsed = parse_glb(ROOT / glb_rel)
        low_spec, high_spec = spec.parts_bounds(entry_spec["parts"])
        bounds = world_bounds(ROOT / glb_rel)
        if bounds is None:
            report.error(f"{equipment_id}: the assembled world bounds cannot be read from the GLB")
        else:
            low_world, high_world = bounds
            for axis, key in enumerate(("x", "y", "z")):
                if abs(low_world[axis] - low_spec[axis]) > 0.02:
                    report.error(f"{equipment_id}: GLB {key} min {low_world[axis]:.3f} m "
                                 f"does not match the spec {low_spec[axis]:.3f} m")
                if abs(high_world[axis] - high_spec[axis]) > 0.02:
                    report.error(f"{equipment_id}: GLB {key} max {high_world[axis]:.3f} m "
                                 f"does not match the spec {high_spec[axis]:.3f} m")
        if parsed.meshes != len(entry_spec["parts"]):
            report.error(f"{equipment_id}: GLB has {parsed.meshes} meshes, "
                         f"expected {len(entry_spec['parts'])}")
        missing_parts = (set(part["name"] for part in entry_spec["parts"])
                         - set(parsed.parts or []))
        if missing_parts:
            report.error(f"{equipment_id}: GLB is missing part(s) {sorted(missing_parts)}")
        if parsed.triangles <= 0:
            report.error(f"{equipment_id}: GLB has no triangles")
    for equipment_id in spec.EQUIPMENT:
        if equipment_id not in by_id:
            report.error(f"equipment '{equipment_id}' is defined in the spec but not in the library")
    return by_id


def check_designs(report: Report, index: dict[str, Any],
                  equipment_by_id: dict[str, dict[str, Any]]) -> dict[str, Any]:
    designs = index.get("designs") or []
    if len(designs) != 16:
        report.error(f"expected 16 garage configurations, found {len(designs)}")
    per_category: dict[str, int] = {}
    room_signature: set[str] = set()
    bounds_low = spec.ROOM["interior_bounds_m"]["min"]
    bounds_high = spec.ROOM["interior_bounds_m"]["max"]
    bay_low = spec.ROOM["vehicle_bay"]["min"]
    bay_high = spec.ROOM["vehicle_bay"]["max"]
    placements_checked = 0
    room_ids: set[str] = set()
    for design in designs:
        config_id = str(design.get("config_id") or "")
        category = str(design.get("category") or "")
        per_category[category] = per_category.get(category, 0) + 1
        config_path = design.get("config_path")
        if not config_path:
            report.error(f"{config_id}: no config_path")
            continue
        config = load_json(ROOT / config_path)
        if not isinstance(config, dict):
            report.error(f"{config_id}: cannot read {config_path}")
            continue
        meta_path = design.get("metadata_path")
        if meta_path:
            check_asset_metadata(ROOT / meta_path, report, config_id)

        room = config.get("room") or {}
        room_signature.add(json.dumps({
            "room_id": room.get("room_id"), "glb": room.get("glb"),
            "dimensions": [room.get("width_m"), room.get("length_m"), room.get("height_m")],
        }, sort_keys=True))
        room_ids.add(str(room.get("room_id")))
        if room.get("glb") != index.get("room", {}).get("glb"):
            report.error(f"{config_id}: uses a different room GLB than the shared base room")
        for key in ("width_m", "length_m", "height_m"):
            if room.get(key) != spec.ROOM[key]:
                report.error(f"{config_id}: room {key} differs from the shared room")

        placements = config.get("placements") or []
        if not placements:
            report.error(f"{config_id}: has no equipment placements")
        boxes: list[tuple[str, tuple[list[float], list[float]], bool]] = []
        for placement in placements:
            equipment_id = str(placement.get("equipment_id") or "")
            record = equipment_by_id.get(equipment_id)
            if record is None:
                report.error(f"{config_id}: places unknown equipment '{equipment_id}'")
                continue
            if not placement.get("glb"):
                report.error(f"{config_id}: placement of '{equipment_id}' has no GLB")
            entry = spec.EQUIPMENT[equipment_id]
            low, high = spec.parts_bounds(entry["parts"])
            position = [float(v) for v in (placement.get("position_m") or [0.0, 0.0, 0.0])]
            rotation = float(placement.get("rotation_y_deg") or 0.0)
            aabb = world_aabb(low, high, rotation, position)
            placements_checked += 1
            wall = str(placement.get("wall") or "")
            for axis, key in ((0, "x"), (2, "z")):
                if aabb[0][axis] < bounds_low[axis] - TOLERANCE_M:
                    report.error(f"{config_id}: '{equipment_id}' leaves the room on {key}- "
                                 f"({aabb[0][axis]:.2f} m)")
                if aabb[1][axis] > bounds_high[axis] + TOLERANCE_M:
                    report.error(f"{config_id}: '{equipment_id}' leaves the room on {key}+ "
                                 f"({aabb[1][axis]:.2f} m)")
            if wall == "vehicle_bay":
                if not entry["bay_allowed"]:
                    report.error(f"{config_id}: '{equipment_id}' stands in the vehicle bay but is "
                                 "not marked bay_allowed")
                if aabb[0][0] < bay_low[0] - TOLERANCE_M or aabb[1][0] > bay_high[0] + TOLERANCE_M:
                    report.error(f"{config_id}: bay item '{equipment_id}' extends outside the bay in x")
                if aabb[0][2] < bay_low[2] - TOLERANCE_M or aabb[1][2] > bay_high[2] + TOLERANCE_M:
                    report.error(f"{config_id}: bay item '{equipment_id}' extends outside the bay in z")
            elif wall in ("back", "left", "right", "front"):
                plane = {"back": bounds_high[2], "front": bounds_low[2],
                         "left": bounds_low[0], "right": bounds_high[0]}[wall]
                axis = 2 if wall in ("back", "front") else 0
                edge = aabb[1][axis] if wall in ("back", "right") else aabb[0][axis]
                if abs(edge - plane) > 0.05:
                    report.error(f"{config_id}: '{equipment_id}' is not flush with the {wall} wall "
                                 f"(edge {edge:.3f} m, wall {plane:.3f} m)")
            elif wall == "ceiling":
                if abs(aabb[1][1] - spec.ROOM["height_m"]) > 0.05:
                    report.error(f"{config_id}: ceiling light '{equipment_id}' is not hung from the "
                                 "ceiling")
            boxes.append((equipment_id, aabb, wall == "vehicle_bay"))

        for first in range(len(boxes)):
            for second in range(first + 1, len(boxes)):
                name_a, box_a, bay_a = boxes[first]
                name_b, box_b, bay_b = boxes[second]
                if bay_a and bay_b:
                    continue  # two bay items may share the bay (a lift and a drain unit)
                if boxes_overlap(box_a, box_b):
                    report.error(f"{config_id}: '{name_a}' and '{name_b}' overlap")

    if len(room_signature) > 1:
        report.error(f"the 16 configurations use {len(room_signature)} different room definitions")
    if len(room_ids) > 1:
        report.error(f"the configurations name {len(room_ids)} different room ids")
    for category in spec.CATEGORY_META:
        if per_category.get(category, 0) != 4:
            report.error(f"category '{category}' has {per_category.get(category, 0)} designs, expected 4")
    for category in per_category:
        if category not in spec.CATEGORY_META:
            report.error(f"unknown garage category '{category}'")
    return {"designs": len(designs), "per_category": per_category,
            "placements_checked": placements_checked,
            "room_definitions": len(room_signature)}


def check_customization(report: Report, index: dict[str, Any]) -> dict[str, Any]:
    asset_index = load_json(ROOT / "ASSET_INDEX.json") or {}
    assets = {str(a["asset_id"]): a for a in asset_index.get("assets") or []}
    customization = load_json(GARAGE_DATA / "customization.json") or {}
    features = customization.get("features") or []
    if len(features) != len(spec.CUSTOMIZATION_FEATURES):
        report.error(f"customization.json lists {len(features)} features, "
                     f"the spec defines {len(spec.CUSTOMIZATION_FEATURES)}")
    feature_ids = {str(f.get("feature_id")) for f in features}
    for feature in spec.CUSTOMIZATION_FEATURES:
        if feature["feature_id"] not in feature_ids:
            report.error(f"feature '{feature['feature_id']}' is missing from customization.json")
    option_count = 0
    by_category: dict[str, int] = {}
    for library in customization.get("libraries") or []:
        category = str(library.get("category") or "")
        options = library.get("options") or []
        by_category[category] = len(options)
        if library.get("feature") not in feature_ids:
            report.error(f"library '{category}' points at unknown feature {library.get('feature')!r}")
        for option in options:
            option_count += 1
            asset_id = str(option.get("asset_id") or "")
            asset = assets.get(asset_id)
            if asset is None:
                report.error(f"customization option '{asset_id}' is not in ASSET_INDEX.json")
                continue
            if option.get("glb") != asset.get("local_path"):
                report.error(f"customization option '{asset_id}' points at a different GLB path")
            if option.get("triangle_count") != asset.get("polygon_count"):
                report.error(f"customization option '{asset_id}' triangle count differs from the index")
            if not str(asset.get("license_type") or "").strip():
                report.error(f"customization option '{asset_id}' has no licence in the index")
            record_path = ENVIRONMENT_ROOT / "customization" / category / asset_id / "metadata.json"
            record = load_json(record_path)
            if not isinstance(record, dict):
                report.error(f"customization option '{asset_id}' has no metadata.json at {rel(record_path)}")
                continue
            for field in REQUIRED_ASSET_FIELDS:
                if field not in record:
                    report.error(f"{asset_id}: customization metadata is missing '{field}'")
            if record.get("sha256") != asset.get("sha256"):
                report.error(f"{asset_id}: customization metadata sha256 differs from the index")
    if not option_count:
        report.error("no customization option is available")
    return {"features": len(features), "options": option_count, "by_category": by_category}


def check_vehicles(report: Report) -> dict[str, Any]:
    vehicle_index = load_json(GARAGE_DATA / "vehicles" / "index.json") or {}
    summaries = vehicle_index.get("vehicles") or []
    if vehicle_index.get("count") != len(summaries):
        report.error("data/garage/vehicles/index.json count does not match its list")
    checked = 0
    best = {"asset_id": None, "score": -1}
    for summary in summaries:
        asset_id = str(summary.get("asset_id") or "")
        detail_path = summary.get("detail_path")
        document = load_json(ROOT / str(detail_path)) if detail_path else None
        if not isinstance(document, dict):
            report.error(f"{asset_id}: cannot read its vehicle detail file")
            continue
        glb_path = document.get("local_path")
        if not glb_path or not (ROOT / str(glb_path)).is_file():
            report.error(f"{asset_id}: its GLB is not in the git tree at {glb_path!r}")
        features = document.get("features") or {}
        mesh_names = set(document.get("mesh_names") or [])
        for feature_id, feature in features.items():
            targets = feature.get("targets") or []
            supported = bool(feature.get("supported"))
            if supported != bool(targets):
                report.error(f"{asset_id}: feature '{feature_id}' support disagrees with its targets")
            for name in targets:
                if name not in mesh_names:
                    report.error(f"{asset_id}: feature '{feature_id}' targets a mesh the GLB lacks "
                                 f"({name!r})")
            if supported and not feature.get("note"):
                report.error(f"{asset_id}: feature '{feature_id}' has no note")
        supported_count = sum(1 for f in features.values() if f.get("supported"))
        if document.get("supported_feature_count") != supported_count:
            report.error(f"{asset_id}: supported_feature_count does not match its features")
        score = document.get("compatibility_score") or {}
        breakdown = score.get("breakdown") or {}
        if sum(int(v) for v in breakdown.values()) != score.get("score"):
            report.error(f"{asset_id}: compatibility score is not the sum of its breakdown")
        if not (0 <= int(score.get("score") or 0) <= 100):
            report.error(f"{asset_id}: compatibility score is outside 0-100")
        if int(summary.get("compatibility_score") or -1) != score.get("score"):
            report.error(f"{asset_id}: the vehicle index score differs from its detail file")
        if score.get("score", 0) > best["score"]:
            best = {"asset_id": asset_id, "score": score.get("score")}
        checked += 1
    if not checked:
        report.error("no vehicle can be loaded by the garage")
    return {"vehicles": checked, "best_customizable": best}


def check_fitment(report: Report) -> dict[str, Any]:
    """Phase 6.1: the attachment-point and fitment records must be honest."""
    fitment_dir = GARAGE_DATA / "fitment"
    index = load_json(fitment_dir / "index.json")
    if not isinstance(index, dict):
        report.error("data/garage/fitment/index.json is missing (run build_fitment.py)")
        return {"vehicles": 0, "attachment_points": 0, "verdicts": {}}
    vehicles = index.get("vehicles") or []
    if index.get("count") != len(vehicles):
        report.error("data/garage/fitment/index.json count does not match its list")
    parts_doc = load_json(fitment_dir / "parts.json") or {}
    asset_index = load_json(ROOT / "ASSET_INDEX.json") or {}
    known_assets = {str(a.get("asset_id")) for a in asset_index.get("assets") or []}
    for part in parts_doc.get("parts") or []:
        if part.get("asset_id") not in known_assets:
            report.error(f"fitment part {part.get('asset_id')!r} is not in ASSET_INDEX.json")
        if part.get("scale_known") and not part.get("size_m"):
            report.error(f"fitment part {part.get('asset_id')} claims a known scale with no size")

    attachments = 0
    verdicts: dict[str, int] = {}
    for summary in vehicles:
        asset_id = str(summary.get("asset_id") or "")
        detail_path = summary.get("detail_path")
        document = load_json(ROOT / str(detail_path)) if detail_path else None
        if not isinstance(document, dict):
            report.error(f"fitment {asset_id}: cannot read its record")
            continue
        coordinate = document.get("coordinate_system") or {}
        for key in ("units", "up_axis", "forward_axis", "origin"):
            if not coordinate.get(key):
                report.error(f"fitment {asset_id}: the coordinate system does not state {key}")
        points = document.get("attachment_points") or []
        if not points:
            report.error(f"fitment {asset_id}: no attachment point was computed")
        bounds_low = coordinate.get("vehicle_bounds_min_m") or [0, 0, 0]
        bounds_high = coordinate.get("vehicle_bounds_max_m") or [0, 0, 0]
        for point in points:
            attachments += 1
            position = point.get("point_m") or []
            if len(position) != 3:
                report.error(f"fitment {asset_id}: attachment {point.get('id')} has no 3-axis point")
                continue
            for axis in range(3):
                if (position[axis] < bounds_low[axis] - 0.05
                        or position[axis] > bounds_high[axis] + 0.05):
                    report.error(f"fitment {asset_id}: attachment {point.get('id')} lies outside "
                                 "the vehicle's own bounds")
            if point.get("confidence") != "computed":
                report.error(f"fitment {asset_id}: attachment {point.get('id')} claims confidence "
                             f"{point.get('confidence')!r}; computed is the only honest value")
            envelope = point.get("envelope_m") or {}
            for key in ("x", "y", "z"):
                if float(envelope.get(key) or 0.0) <= 0.0:
                    report.error(f"fitment {asset_id}: attachment {point.get('id')} has a zero "
                                 f"{key} envelope")
        counts: dict[str, int] = {}
        for row in document.get("fitment") or []:
            verdict = str(row.get("verdict") or "")
            verdicts[verdict] = verdicts.get(verdict, 0) + 1
            counts[verdict] = counts.get(verdict, 0) + 1
            if verdict not in ("geometric_match", "interference", "proportion_mismatch",
                               "scale_unknown", "not_evaluated", "no_attachment"):
                report.error(f"fitment {asset_id}: unknown verdict {verdict!r}")
            # A confirmed fitment is only allowed where a documented entry exists.
            if row.get("confirmed_fitment") and not document.get("documented_compatibility_entries"):
                report.error(f"fitment {asset_id}: {row.get('part_asset_id')} claims a confirmed "
                             "fitment with no documented compatibility entry")
            if row.get("documented_compatibility") != "none_recorded" and not \
                    document.get("documented_compatibility_entries"):
                report.error(f"fitment {asset_id}: {row.get('part_asset_id')} claims documented "
                             f"compatibility {row.get('documented_compatibility')!r} with no entry")
        if counts != (document.get("verdict_counts") or {}):
            report.error(f"fitment {asset_id}: verdict_counts does not match its fitment rows")
    return {"vehicles": len(vehicles), "attachment_points": attachments, "verdicts": verdicts}


def check_acquired(report: Report) -> dict[str, Any]:
    """Phase 6.1: acquired real assets must carry their own evidence."""
    equipment_path = ACQUIRED_DATA / "equipment.json"
    materials_path = ACQUIRED_DATA / "materials.json"
    equipment_doc = load_json(equipment_path) or {}
    materials_doc = load_json(materials_path) or {}
    equipment = equipment_doc.get("equipment") or []
    materials = materials_doc.get("materials") or []
    required = ["asset_id", "name", "source_url", "creator", "license", "triangle_count",
                "sha256", "validation_status", "local_path", "metadata_path"]
    seen_hashes: set[str] = set()
    for row in equipment:
        asset_id = str(row.get("asset_id") or "")
        meta = load_json(ROOT / str(row.get("metadata_path") or ""))
        if not isinstance(meta, dict):
            report.error(f"acquired equipment {asset_id}: metadata.json is missing")
            continue
        for field in required:
            if not str(meta.get(field) or "").strip() and meta.get(field) != 0:
                report.error(f"acquired equipment {asset_id}: metadata.json has no '{field}'")
        if meta.get("source_type") != "acquired":
            report.error(f"acquired equipment {asset_id}: source_type is {meta.get('source_type')!r}, "
                         "expected 'acquired' (it must not be mixed with the placeholders)")
        if meta.get("accuracy_class") == "D" and meta.get("source_type") == "generated":
            report.error(f"acquired equipment {asset_id}: a generated placeholder is listed as real")
        if not meta.get("preview_path") or not (ROOT / str(meta["preview_path"])).is_file():
            report.error(f"acquired equipment {asset_id}: no preview image is stored")
        glb_rel = str(meta.get("local_path") or "")
        glb = ROOT / glb_rel
        if not glb_rel or not glb.is_file():
            report.error(f"acquired equipment {asset_id}: its GLB is not stored")
            continue
        if glb_rel.startswith("data/garage_environments/garage_equipment/"):
            report.error(f"acquired equipment {asset_id}: stored among the generated placeholders")
        parsed = parse_glb(glb)
        if not parsed.valid:
            report.error(f"acquired equipment {asset_id}: GLB errors: {'; '.join(parsed.errors[:3])}")
        if meta.get("sha256") != parsed.sha256:
            report.error(f"acquired equipment {asset_id}: sha256 does not match its GLB")
        if int(meta.get("triangle_count") or 0) != parsed.triangles:
            report.error(f"acquired equipment {asset_id}: triangle count does not match its GLB")
        digest = str(meta.get("sha256") or "")
        if digest in seen_hashes:
            report.error(f"acquired equipment {asset_id}: duplicate SHA-256")
        seen_hashes.add(digest)
        licence = str(meta.get("license") or "")
        if licence and licence not in ("CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0"):
            report.error(f"acquired equipment {asset_id}: licence {licence!r} is not a "
                         "redistribution-permitted licence")
        for key in ("professional_category", "download_status", "conversion_history",
                    "asset_quality"):
            if not meta.get(key):
                report.warn(f"acquired equipment {asset_id}: metadata.json has no '{key}' yet "
                            "(the acquisition step completes it without downloading)")
    for row in materials:
        asset_id = str(row.get("asset_id") or "")
        meta = load_json(ROOT / str(row.get("metadata_path") or ""))
        if not isinstance(meta, dict):
            report.error(f"acquired material {asset_id}: metadata.json is missing")
            continue
        if meta.get("source_type") != "acquired":
            report.error(f"acquired material {asset_id}: source_type is not 'acquired'")
        maps = meta.get("maps") or {}
        if "Diffuse" not in maps:
            report.error(f"acquired material {asset_id}: no colour map is stored")
        for name, entry in maps.items():
            path = ROOT / str(entry.get("path") or "")
            if not path.is_file():
                report.error(f"acquired material {asset_id}: the {name} map is not stored")
                continue
            data = path.read_bytes()
            if not (data.startswith(b"\xff\xd8\xff") or data.startswith(b"\x89PNG")):
                report.error(f"acquired material {asset_id}: the {name} map is not a JPEG or PNG")
    return {"equipment": len(equipment), "materials": len(materials)}


def check_phase6_2(report: Report) -> dict[str, Any]:
    """Phase 6.2: functional equipment specs and the evidence-based fitment fields."""
    functions = load_json(GARAGE_DATA / "equipment_functions.json")
    if not isinstance(functions, dict):
        report.error("data/garage/equipment_functions.json is missing "
                     "(run build_equipment_functions.py)")
    else:
        entries = functions.get("entries") or []
        placeholders = (load_json(GARAGE_DATA / "equipment.json") or {}).get("equipment") or []
        acquired = (load_json(ACQUIRED_DATA / "equipment.json") or {}).get("equipment") or []
        if len(entries) != len(placeholders) + len(acquired):
            report.error(f"equipment_functions lists {len(entries)} entries, expected "
                         f"{len(placeholders) + len(acquired)}")
        categories = functions.get("professional_categories") or []
        if len(categories) != 16:
            report.error(f"equipment_functions lists {len(categories)} professional categories, "
                         "expected 16")
        for row in categories:
            if not row.get("slot") or not row.get("status"):
                report.error(f"professional category {row.get('category_id')} is incomplete")
        for entry in entries:
            if not entry.get("function") or not entry.get("capability"):
                report.error(f"{entry.get('asset_id')}: no function is declared")
            if not str(entry.get("operational_claim") or "").startswith("Declared behaviour"):
                report.error(f"{entry.get('asset_id')}: its operational claim is not a declared "
                             "behaviour")
            if not entry.get("not_simulated"):
                report.error(f"{entry.get('asset_id')}: it does not state what is not simulated")
            if entry.get("function") == "diagnostic" and not (entry.get("obd_interface") or {}).get(
                    "port"):
                report.error(f"{entry.get('asset_id')}: a diagnostic item has no OBD interface "
                             "point")
            if entry.get("function") == "dyno" and not entry.get("vehicle_positioning"):
                report.error(f"{entry.get('asset_id')}: a dyno item has no vehicle positioning "
                             "specification")
            if entry.get("support_height_m") is not None and float(entry["support_height_m"]) <= 0:
                report.error(f"{entry.get('asset_id')}: support height is not positive")

    specs = load_json(GARAGE_DATA / "fitment" / "specifications.json")
    documented_fields = 0
    flagged = 0
    if not isinstance(specs, dict):
        report.error("data/garage/fitment/specifications.json is missing")
    else:
        evidence = load_json(GARAGE_DATA / "fitment" / "evidence" / "index.json") or {}
        entries = evidence.get("entries") or []
        if int(specs.get("evidence_entries") or 0) != len(entries):
            report.error("specifications.json evidence count does not match the evidence drop")
        for entry in entries:
            for key in ("value", "source_url", "source_type", "applicable_range",
                        "verification_status"):
                if not str(entry.get(key) or "").strip():
                    report.error(f"evidence entry {entry.get('vehicle_asset_id')} has no {key}")
        for row in specs.get("vehicles") or []:
            asset_id = row.get("asset_id")
            fields = row.get("fields") or {}
            for name, field in fields.items():
                status = field.get("status")
                if status == "documented":
                    documented_fields += 1
                    for key in ("source_url", "source_type", "applicable_range",
                                "verification_status"):
                        if not str(field.get(key) or "").strip():
                            report.error(f"{asset_id}: field {name} is documented with no {key}")
                    if not entries:
                        report.error(f"{asset_id}: field {name} is documented while the evidence "
                                     "drop is empty")
                elif status == "unknown":
                    if field.get("value") not in (None, "", [], {}):
                        flagged += 1
                        report.error(f"{asset_id}: field {name} is unknown but carries a value")
                elif status == "recorded_in_repository":
                    if not field.get("source_url") and not field.get("source_type"):
                        report.error(f"{asset_id}: field {name} is recorded with no source")
            counted = sum(1 for field in fields.values() if field.get("status") == "documented")
            if counted != row.get("documented_field_count"):
                report.error(f"{asset_id}: documented_field_count does not match its fields")
        if specs.get("confirmed_fitment_claimed") and not entries:
            report.error("specifications.json claims a confirmed fitment with no evidence entry")
    return {"function_entries": len((functions or {}).get("entries") or []),
            "documented_fields": documented_fields, "flagged_unknown": flagged}


def write_outputs(report: Report, counts: dict[str, Any]) -> None:
    document = {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "note": "Result of validating the Phase 6.0 garage module: the shared room, the 16 "
                "configurations, the generated equipment library, the customization options and the "
                "vehicles. A clean result means every check above ran on the stored files.",
        "valid": not report.errors,
        "errors": report.errors,
        "warnings": report.warnings,
        "counts": counts,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = ["# Garage module validation (Phase 6.0)", "",
             "Generated by `07_TOOLS_AND_CONVERSION/Validation/validate_garage.py`.", "",
             f"- Valid: **{document['valid']}**",
             f"- Errors: **{len(report.errors)}**",
             f"- Warnings: **{len(report.warnings)}**",
             f"- Garage configurations: **{counts.get('designs', 0)}** on "
             f"**{counts.get('room_architectures', 0)}** room architecture",
             f"- Equipment library: **{counts.get('equipment_assets', 0)}** generated GLBs",
             f"- Customization: **{counts.get('customization_features', 0)}** features, "
             f"**{counts.get('customization_options_total', 0)}** library options",
             f"- Vehicles the garage can load: **{counts.get('vehicles', 0)}**",
             f"- Placements checked: **{counts.get('placements_checked', 0)}**", ""]
    if report.errors:
        lines += ["## Errors", ""] + [f"- {item}" for item in report.errors] + [""]
    if report.warnings:
        lines += ["## Warnings", ""] + [f"- {item}" for item in report.warnings] + [""]
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    report = Report()
    index = load_json(GARAGE_DATA / "index.json")
    if not isinstance(index, dict):
        print("cannot read data/garage/index.json; run build_garage.py first", file=sys.stderr)
        return 1
    equipment_doc = load_json(GARAGE_DATA / "equipment.json") or {}

    room_result = check_room(report, index)
    equipment_by_id = check_equipment(report, equipment_doc)
    design_result = check_designs(report, index, equipment_by_id)
    customization_result = check_customization(report, index)
    vehicle_result = check_vehicles(report)
    fitment_result = check_fitment(report)
    acquired_result = check_acquired(report)
    phase62_result = check_phase6_2(report)

    counts = {
        "room_architectures": 1,
        "designs": design_result["designs"],
        "designs_per_category": design_result["per_category"],
        "placements_checked": design_result["placements_checked"],
        "room_definitions": design_result["room_definitions"],
        "equipment_assets": len(equipment_by_id),
        "customization_features": customization_result["features"],
        "customization_options_total": customization_result["options"],
        "customization_options": customization_result["by_category"],
        "vehicles": vehicle_result["vehicles"],
        "best_customizable": vehicle_result["best_customizable"],
        "fitment_vehicles": fitment_result["vehicles"],
        "attachment_points": fitment_result["attachment_points"],
        "fitment_verdicts": fitment_result["verdicts"],
        "acquired_equipment": acquired_result["equipment"],
        "acquired_materials": acquired_result["materials"],
        "function_entries": phase62_result["function_entries"],
        "documented_fitment_fields": phase62_result["documented_fields"],
    }
    write_outputs(report, counts)
    print(f"garage validation: {len(report.errors)} error(s), {len(report.warnings)} warning(s); "
          f"{counts['designs']} configurations on {counts['room_definitions']} room definition(s), "
          f"{counts['equipment_assets']} equipment assets, {counts['vehicles']} vehicles, "
          f"{counts['attachment_points']} attachment points, "
          f"{counts['acquired_equipment']} acquired equipment, "
          f"{counts['acquired_materials']} acquired material sets")
    for item in report.errors[:20]:
        print(f"  error: {item}", file=sys.stderr)
    return 1 if report.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
