#!/usr/bin/env python3
"""Generate the garage room shell and the garage equipment library as real GLBs.

Pure standard library: the GLBs are written here from the part lists in
``garage_spec.py`` (boxes and capped cylinders), so the repository owns the
geometry it ships. Nothing is downloaded and nothing is claimed to be a scan of
real equipment: every asset record says ``source_type: generated`` and accuracy
class D.

Writes (and rewrites only when the bytes change, so a re-run is idempotent):

  data/garage_environments/base_room/garage_room_shell_v1/garage_room_shell_v1.glb
  data/garage_environments/garage_equipment/<folder>/<equipment_id>/<equipment_id>.glb

Every part is its own node with its own mesh name, stored in its assembled
position, so the GLB bounds are the bounds of the whole asset and the garage app
can colour a material role or hide a single part. Each part's own centre is kept
in its node extras (``part_centre_m``). Material roles follow
``garage_spec.MATERIALS``: the GLB carries the neutral default and a garage
configuration overrides the colour at runtime.
"""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import garage_spec as spec  # noqa: E402

GENERATOR = "07_TOOLS_AND_CONVERSION/Garage/generate_garage_glbs.py"
ENVIRONMENT_ROOT = ROOT / spec.GARAGE_ENVIRONMENT_ROOT

COMPONENT_FLOAT = 5126
COMPONENT_UNSIGNED_INT = 5125
TARGET_ARRAY_BUFFER = 34962
TARGET_ELEMENT_ARRAY_BUFFER = 34963

# The equipment library folder for each equipment subcategory.
SUBCATEGORY_FOLDER = {
    "oil_service": "oil_service",
    "electrical": "electrical",
    "mechanical": "mechanical",
    "tuning": "tuning",
    "lighting": "lighting",
    "furniture": "furniture",
}


# ------------------------------------------------------------------ primitives
def box_geometry(size: list[float]) -> tuple[list[list[float]], list[list[float]], list[int],
                                           list[list[float]]]:
    """A box centred on its own origin: 24 vertices, face normals, 12 triangles, UVs.

    The UVs are in metres (the two world axes of the face), so an acquired PBR
    texture tiles at a real size when the material's repeat is 1 / tile metres.
    """
    hx, hy, hz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    faces = [
        ((1.0, 0.0, 0.0), [(hx, -hy, hz), (hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz)]),
        ((-1.0, 0.0, 0.0), [(-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz), (-hx, hy, -hz)]),
        ((0.0, 1.0, 0.0), [(-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz), (-hx, hy, -hz)]),
        ((0.0, -1.0, 0.0), [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz)]),
        ((0.0, 0.0, 1.0), [(-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]),
        ((0.0, 0.0, -1.0), [(hx, -hy, -hz), (-hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz)]),
    ]
    positions: list[list[float]] = []
    normals: list[list[float]] = []
    uvs: list[list[float]] = []
    indices: list[int] = []
    for normal, corners in faces:
        base = len(positions)
        for corner in corners:
            positions.append([round(corner[0], 6), round(corner[1], 6), round(corner[2], 6)])
            normals.append([normal[0], normal[1], normal[2]])
            # The two axes that lie in the face plane, in metres.
            if abs(normal[0]) > 0.5:
                uvs.append([round(corner[2], 6), round(corner[1], 6)])
            elif abs(normal[1]) > 0.5:
                uvs.append([round(corner[0], 6), round(corner[2], 6)])
            else:
                uvs.append([round(corner[0], 6), round(corner[1], 6)])
        indices.extend([base, base + 1, base + 2, base, base + 2, base + 3])
    return positions, normals, indices, uvs


def _rotate_to_axis(positions: list[list[float]], normals: list[list[float]],
                    axis: str) -> None:
    """Turn a Y-aligned cylinder onto the x or the z axis, in place."""
    if axis == "x":  # rotate -90 degrees about Z: (x, y, z) -> (y, -x, z)
        for point, normal in zip(positions, normals):
            point[0], point[1] = point[1], -point[0]
            normal[0], normal[1] = normal[1], -normal[0]
    elif axis == "z":  # rotate 90 degrees about X: (x, y, z) -> (x, -z, y)
        for point, normal in zip(positions, normals):
            point[1], point[2] = -point[2], point[1]
            normal[1], normal[2] = -normal[2], normal[1]


def cylinder_geometry(radius: float, height: float, segments: int,
                      axis: str = "y") -> tuple[list[list[float]], list[list[float]], list[int],
                                               list[list[float]]]:
    """A capped cylinder centred on its own origin, aligned to ``axis``, with UVs."""
    import math

    segments = max(int(segments), 6)
    half = height / 2.0
    positions: list[list[float]] = []
    normals: list[list[float]] = []
    uvs: list[list[float]] = []
    indices: list[int] = []
    step = 2.0 * math.pi / segments
    ring: list[tuple[float, float]] = []
    for index in range(segments + 1):
        angle = step * index
        ring.append((math.cos(angle), math.sin(angle)))

    # Side wall: two triangles per segment, wound counter-clockwise from outside.
    for index in range(segments):
        c0, s0 = ring[index]
        c1, s1 = ring[index + 1]
        base = len(positions)
        positions.extend([[radius * c0, -half, radius * s0], [radius * c0, half, radius * s0],
                          [radius * c1, half, radius * s1], [radius * c1, -half, radius * s1]])
        normals.extend([[c0, 0.0, s0], [c0, 0.0, s0], [c1, 0.0, s1], [c1, 0.0, s1]])
        # u is the arc length, v the height, both in metres.
        u0 = radius * step * index
        u1 = radius * step * (index + 1)
        uvs.extend([[u0, -half], [u0, half], [u1, half], [u1, -half]])
        indices.extend([base, base + 1, base + 2, base, base + 2, base + 3])

    # Top cap (normal +Y) and bottom cap (normal -Y).
    for sign in (1.0, -1.0):
        centre = len(positions)
        positions.append([0.0, sign * half, 0.0])
        normals.append([0.0, sign, 0.0])
        uvs.append([0.0, 0.0])
        ring_base = len(positions)
        for index in range(segments + 1):
            c, s = ring[index]
            positions.append([radius * c, sign * half, radius * s])
            normals.append([0.0, sign, 0.0])
            uvs.append([round(radius * c, 6), round(radius * s, 6)])
        for index in range(segments):
            a = ring_base + index
            b = ring_base + index + 1
            if sign > 0:
                indices.extend([centre, b, a])
            else:
                indices.extend([centre, a, b])

    for point, normal in zip(positions, normals):
        point[0], point[1], point[2] = round(point[0], 6), round(point[1], 6), round(point[2], 6)
        normal[0], normal[1], normal[2] = round(normal[0], 6), round(normal[1], 6), round(normal[2], 6)
    if axis in ("x", "z"):
        _rotate_to_axis(positions, normals, axis)
    return positions, normals, indices, uvs


def part_geometry(part: dict) -> tuple[list[list[float]], list[list[float]], list[int],
                                       list[list[float]]]:
    if part["shape"] == "box":
        return box_geometry(part["size"])
    return cylinder_geometry(part["radius"], part["height"], part.get("segments", 20),
                             part.get("axis", "y"))


# ------------------------------------------------------------------ glb writer
def _pad4(data: bytes, fill: bytes = b"\x00") -> bytes:
    remainder = len(data) % 4
    return data if remainder == 0 else data + fill * (4 - remainder)


def material_document(role: str) -> dict:
    """The glTF material for one role, from ``garage_spec.MATERIALS``."""
    preset = spec.MATERIALS[role]
    material: dict = {
        "name": role,
        "pbrMetallicRoughness": {
            "baseColorFactor": [float(v) for v in preset["baseColorFactor"]],
            "metallicFactor": float(preset.get("metallic", 0.0)),
            "roughnessFactor": float(preset.get("roughness", 0.7)),
        },
    }
    if "emissive" in preset:
        material["emissiveFactor"] = [float(v) for v in preset["emissive"]]
    if "alpha" in preset:
        material["alphaMode"] = "BLEND"
    return material


def build_glb(scene_name: str, parts: list[dict]) -> bytes:
    """Write a GLB with one node and one mesh per part, each pivoted on the part."""
    binary = bytearray()
    buffer_views: list[dict] = []
    accessors: list[dict] = []
    meshes: list[dict] = []
    nodes: list[dict] = []
    materials: list[dict] = []
    material_index: dict[str, int] = {}

    def add_view(data: bytes, target: int) -> int:
        offset = len(binary)
        if offset % 4:
            binary.extend(b"\x00" * (4 - offset % 4))
            offset = len(binary)
        binary.extend(data)
        buffer_views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(data),
                             "target": target})
        return len(buffer_views) - 1

    def add_accessor(view: int, component_type: int, count: int, kind: str,
                     low: list[float] | None = None, high: list[float] | None = None) -> int:
        accessor: dict = {"bufferView": view, "componentType": component_type,
                          "count": count, "type": kind}
        if low is not None and high is not None:
            accessor["min"] = low
            accessor["max"] = high
        accessors.append(accessor)
        return len(accessors) - 1

    for part in parts:
        positions, normals, indices, uvs = part_geometry(part)
        if not positions or not indices:
            continue
        # Every part is stored in its assembled position, so the GLB bounds are the
        # bounds of the whole asset and a viewer can measure it without reading the
        # node transforms. The part's own centre is kept in the node extras.
        offset = part["pos"]
        positions = [[round(point[0] + offset[0], 6), round(point[1] + offset[1], 6),
                      round(point[2] + offset[2], 6)] for point in positions]
        flat_positions = [value for point in positions for value in point]
        flat_normals = [value for normal in normals for value in normal]
        flat_uvs = [value for uv in uvs for value in uv]
        low = [min(point[axis] for point in positions) for axis in range(3)]
        high = [max(point[axis] for point in positions) for axis in range(3)]

        position_view = add_view(struct.pack(f"<{len(flat_positions)}f", *flat_positions),
                                 TARGET_ARRAY_BUFFER)
        normal_view = add_view(struct.pack(f"<{len(flat_normals)}f", *flat_normals),
                               TARGET_ARRAY_BUFFER)
        uv_view = add_view(struct.pack(f"<{len(flat_uvs)}f", *flat_uvs), TARGET_ARRAY_BUFFER)
        index_view = add_view(struct.pack(f"<{len(indices)}I", *indices),
                              TARGET_ELEMENT_ARRAY_BUFFER)

        position_accessor = add_accessor(position_view, COMPONENT_FLOAT, len(positions), "VEC3",
                                         low, high)
        normal_accessor = add_accessor(normal_view, COMPONENT_FLOAT, len(normals), "VEC3")
        uv_accessor = add_accessor(uv_view, COMPONENT_FLOAT, len(uvs), "VEC2")
        index_accessor = add_accessor(index_view, COMPONENT_UNSIGNED_INT, len(indices), "SCALAR")

        role = part["mat"]
        if role not in material_index:
            material_index[role] = len(materials)
            materials.append(material_document(role))

        mesh_index = len(meshes)
        meshes.append({
            "name": part["name"],
            "primitives": [{
                "attributes": {"POSITION": position_accessor, "NORMAL": normal_accessor,
                               "TEXCOORD_0": uv_accessor},
                "indices": index_accessor,
                "material": material_index[role],
                "mode": 4,
            }],
        })
        nodes.append({
            "name": part["name"],
            "mesh": mesh_index,
            "extras": {"material_role": role,
                       "part_centre_m": [round(float(v), 6) for v in part["pos"]],
                       "pivot_basis": "the GLB stores the part in its assembled position; "
                                      "part_centre_m is the part's own centre"},
        })

    if not nodes:
        raise ValueError(f"{scene_name}: no parts to write")

    document = {
        "asset": {"version": "2.0", "generator": GENERATOR},
        "scene": 0,
        "scenes": [{"name": scene_name, "nodes": list(range(len(nodes)))}],
        "nodes": nodes,
        "meshes": meshes,
        "materials": materials,
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(binary)}],
    }
    json_chunk = _pad4(json.dumps(document, separators=(",", ":"), ensure_ascii=False)
                       .encode("utf-8"), b" ")
    binary_chunk = _pad4(bytes(binary), b"\x00")
    total = 12 + 8 + len(json_chunk) + 8 + len(binary_chunk)
    out = bytearray()
    out.extend(struct.pack("<4sII", b"glTF", 2, total))
    out.extend(struct.pack("<II", len(json_chunk), 0x4E4F534A))
    out.extend(json_chunk)
    out.extend(struct.pack("<II", len(binary_chunk), 0x004E4942))
    out.extend(binary_chunk)
    return bytes(out)


def write_if_changed(path: Path, data: bytes) -> str:
    """Write the file only when the bytes differ, so a re-run changes nothing."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file() and path.read_bytes() == data:
        return "unchanged"
    existed = path.is_file()
    path.write_bytes(data)
    return "rewritten" if existed else "written"


# ----------------------------------------------------------------------- assets
def room_shell_path() -> Path:
    return ENVIRONMENT_ROOT / "base_room" / "garage_room_shell_v1" / "garage_room_shell_v1.glb"


def equipment_path(equipment_id: str) -> Path:
    entry = spec.EQUIPMENT[equipment_id]
    folder = SUBCATEGORY_FOLDER[entry["subcategory"]]
    return ENVIRONMENT_ROOT / "garage_equipment" / folder / equipment_id / f"{equipment_id}.glb"


def build_room_shell() -> dict[str, str]:
    parts = spec.room_shell_parts()
    data = build_glb(spec.ROOM["room_id"], parts)
    status = write_if_changed(room_shell_path(), data)
    return {"path": room_shell_path().relative_to(ROOT).as_posix(), "status": status,
            "bytes": len(data), "parts": len(parts)}


def build_equipment() -> list[dict[str, str]]:
    results = []
    for equipment_id in sorted(spec.EQUIPMENT):
        entry = spec.EQUIPMENT[equipment_id]
        data = build_glb(equipment_id, entry["parts"])
        status = write_if_changed(equipment_path(equipment_id), data)
        results.append({"path": equipment_path(equipment_id).relative_to(ROOT).as_posix(),
                        "status": status, "bytes": len(data), "parts": len(entry["parts"])})
    return results


def main() -> int:
    room = build_room_shell()
    equipment = build_equipment()
    written = sum(1 for row in [room, *equipment] if row["status"] != "unchanged")
    print(f"garage GLBs: room shell {room['status']} ({room['bytes']} bytes, {room['parts']} parts); "
          f"{len(equipment)} equipment assets, {written} file(s) changed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
