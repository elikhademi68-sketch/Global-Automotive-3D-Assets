#!/usr/bin/env python3
"""Build an exploded-view assembly record from a GLB file's own node hierarchy.

Reads the glTF JSON chunk of a GLB, composes each node's world transform from
its local translation / rotation / scale (or matrix) exactly as stored in the
file, and writes a JSON document that follows
06_METADATA/Exploded_Views/schema.json.

Rules:
  * hierarchy, names, local transforms and mesh links come only from the file;
  * exploded_position is a computed radial layout (assembly centre + direction x
    offset factor x assembly diagonal) and is marked as computed, with
    mechanical_relationship_claimed = false;
  * no mechanical or assembly relationship that is not present in the file is
    invented.

Usage:
    python3 exploded_view_builder.py PATH.glb --asset-id ID --out OUT.json [--factor 0.25]
"""
from __future__ import annotations

import argparse
import json
import math
import struct
import sys
from pathlib import Path

CHUNK_JSON = 0x4E4F534A


def read_gltf_json(path: Path) -> dict:
    data = path.read_bytes()
    if data[:4] != b"glTF":
        raise ValueError("not a GLB file")
    offset = 12
    while offset + 8 <= len(data):
        length, chunk_type = struct.unpack_from("<II", data, offset)
        offset += 8
        chunk = data[offset:offset + length]
        offset += length
        if chunk_type == CHUNK_JSON:
            return json.loads(chunk.decode("utf-8").rstrip("\x00 "))
    raise ValueError("no JSON chunk")


def mat_identity() -> list[float]:
    return [1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0]


def mat_mul(a: list[float], b: list[float]) -> list[float]:
    out = [0.0] * 16
    for row in range(4):
        for col in range(4):
            out[row * 4 + col] = sum(a[row * 4 + k] * b[k * 4 + col] for k in range(4))
    return out


def mat_from_trs(t: list[float], r: list[float], s: list[float]) -> list[float]:
    x, y, z, w = r
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    x, y, z, w = x / n, y / n, z / n, w / n
    rot = [
        1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 0.0,
        2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 0.0,
        2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y), 0.0,
        0.0, 0.0, 0.0, 1.0,
    ]
    scale = [s[0], 0, 0, 0, 0, s[1], 0, 0, 0, 0, s[2], 0, 0, 0, 0, 1.0]
    trans = mat_identity()
    trans[3], trans[7], trans[11] = t[0], t[1], t[2]
    return mat_mul(mat_mul(trans, rot), scale)


def transform_point(m: list[float], p: list[float]) -> list[float]:
    x, y, z = p
    return [
        m[0] * x + m[1] * y + m[2] * z + m[3],
        m[4] * x + m[5] * y + m[6] * z + m[7],
        m[8] * x + m[9] * y + m[10] * z + m[11],
    ]


def node_local_matrix(node: dict) -> list[float]:
    if isinstance(node.get("matrix"), list) and len(node["matrix"]) == 16:
        raw = [float(v) for v in node["matrix"]]
        # glTF matrices are column-major; convert to row-major for mat_mul.
        return [raw[col * 4 + row] for row in range(4) for col in range(4)]
    t = [float(v) for v in (node.get("translation") or [0.0, 0.0, 0.0])]
    r = [float(v) for v in (node.get("rotation") or [0.0, 0.0, 0.0, 1.0])]
    s = [float(v) for v in (node.get("scale") or [1.0, 1.0, 1.0])]
    return mat_from_trs(t, r, s)


def rounded(values, digits=5):
    return [round(float(v), digits) for v in values]


def build(path: Path, asset_id: str, factor: float) -> dict:
    doc = read_gltf_json(path)
    nodes = doc.get("nodes") or []
    meshes = doc.get("meshes") or []
    accessors = doc.get("accessors") or []

    world: dict[int, list[float]] = {}
    parent: dict[int, int | None] = {}
    hierarchy: dict[int, list[int]] = {}

    def walk(index: int, parent_matrix: list[float], parent_index: int | None, chain: list[int]) -> None:
        if index >= len(nodes) or index in world:
            return
        node = nodes[index]
        matrix = mat_mul(parent_matrix, node_local_matrix(node))
        world[index] = matrix
        parent[index] = parent_index
        hierarchy[index] = chain + [index]
        for child in node.get("children") or []:
            if isinstance(child, int):
                walk(child, matrix, index, hierarchy[index])

    roots: list[int] = []
    for scene in doc.get("scenes") or []:
        roots.extend(i for i in scene.get("nodes") or [] if isinstance(i, int))
    if not roots:
        child_nodes = {c for n in nodes for c in (n.get("children") or [])}
        roots = [i for i in range(len(nodes)) if i not in child_nodes]
    for root in roots:
        walk(root, mat_identity(), None, [])

    # World bounds from accessor min/max of POSITION attributes.
    lo = [math.inf] * 3
    hi = [-math.inf] * 3
    for index, node in enumerate(nodes):
        matrix = world.get(index)
        if matrix is None or not isinstance(node.get("mesh"), int):
            continue
        mesh = meshes[node["mesh"]] if node["mesh"] < len(meshes) else None
        if not mesh:
            continue
        for primitive in mesh.get("primitives") or []:
            position = (primitive.get("attributes") or {}).get("POSITION")
            if not isinstance(position, int) or position >= len(accessors):
                continue
            acc = accessors[position]
            amin, amax = acc.get("min"), acc.get("max")
            if not (isinstance(amin, list) and isinstance(amax, list) and len(amin) >= 3):
                continue
            for corner in (
                (amin[0], amin[1], amin[2]), (amax[0], amin[1], amin[2]),
                (amin[0], amax[1], amin[2]), (amax[0], amax[1], amin[2]),
                (amin[0], amin[1], amax[2]), (amax[0], amin[1], amax[2]),
                (amin[0], amax[1], amax[2]), (amax[0], amax[1], amax[2]),
            ):
                point = transform_point(matrix, [float(v) for v in corner])
                for axis in range(3):
                    lo[axis] = min(lo[axis], point[axis])
                    hi[axis] = max(hi[axis], point[axis])
    if lo[0] == math.inf:
        lo, hi = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
    centre = [(lo[i] + hi[i]) / 2.0 for i in range(3)]
    diagonal = math.dist(lo, hi) or 1.0

    components: list[dict] = []
    for index, node in enumerate(nodes):
        if index not in world:
            continue
        matrix = world[index]
        world_pos = [matrix[3], matrix[7], matrix[11]]
        local_pos = [float(v) for v in (node.get("translation") or [0.0, 0.0, 0.0])]
        local_rot = [float(v) for v in (node.get("rotation") or [0.0, 0.0, 0.0, 1.0])]
        local_scale = [float(v) for v in (node.get("scale") or [1.0, 1.0, 1.0])]
        direction = [world_pos[i] - centre[i] for i in range(3)]
        length = math.sqrt(sum(d * d for d in direction))
        if length < 1e-9:
            direction = [0.0, 1.0, 0.0]
            length = 1.0
        offset = [d / length * diagonal * factor for d in direction]
        components.append({
            "component_id": f"node-{index}",
            "name": node.get("name") or f"node_{index}",
            "parent_id": (f"node-{parent[index]}" if parent.get(index) is not None else None),
            "mesh_index": node.get("mesh") if isinstance(node.get("mesh"), int) else None,
            "local_position": rounded(local_pos),
            "local_rotation": rounded(local_rot),
            "local_scale": rounded(local_scale),
            "world_position": rounded(world_pos),
            "assembly_hierarchy": [f"node-{i}" for i in hierarchy.get(index, [index])],
            "exploded_position": rounded([world_pos[i] + offset[i] for i in range(3)]),
            "exploded_offset": rounded(offset),
            "evidence": "glTF node translation/rotation/scale (or matrix) and parent chain from the source file",
            "mechanical_relationship_claimed": False,
        })

    record = {
        "schema_version": "1.0",
        "assembly_id": f"{asset_id}-EXPLODED",
        "asset_id": asset_id,
        "source": {
            "local_path": str(path).replace("\\", "/"),
            "gltf_version": str((doc.get("asset") or {}).get("version", "2.0")),
            "node_count": len(nodes),
            "mesh_count": len(meshes),
            "basis": "glTF node hierarchy and node TRS as stored in the source GLB; world transforms composed by the builder",
        },
        "units": "metres by glTF convention (Y-up); the GLB declares no unit; quantized assets must be dequantized before measuring",
        "exploded_layout": {
            "basis": "computed_radial_from_assembly_centre",
            "assembly_centre": rounded(centre),
            "assembly_diagonal": round(diagonal, 5),
            "offset_factor": factor,
            "mechanical_relationship_claimed": False,
        },
        "components": components,
        "notes": [
            "Exploded positions are a computed radial layout (direction from the assembly centre x offset factor x diagonal); they are not a mechanical disassembly order.",
            "Hierarchy and local transforms are copied from the source glTF nodes; nodes that already carry pivots in the source (for example a car door) can be rotated in place by a viewer.",
            "Property names that suggest interchangeable parts (left/right, A01/B01 variants) are NOT merged or linked: the source file carries no fitment data.",
        ],
    }
    return record


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build an exploded-view assembly record from a GLB.")
    parser.add_argument("glb")
    parser.add_argument("--asset-id", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--factor", type=float, default=0.25)
    args = parser.parse_args(argv)
    source = Path(args.glb)
    if not source.is_file():
        print(f"error: file not found: {source}", file=sys.stderr)
        return 2
    record = build(source, args.asset_id, args.factor)
    missing = [key for key in ("schema_version", "assembly_id", "asset_id", "source", "units", "components", "exploded_layout") if key not in record]
    if missing:
        print(f"error: record missing keys {missing}", file=sys.stderr)
        return 3
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {out}: {len(record['components'])} components, assembly diagonal {record['exploded_layout']['assembly_diagonal']} units")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
