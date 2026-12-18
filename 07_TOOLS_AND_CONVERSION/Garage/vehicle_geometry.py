"""Read a GLB and return every mesh's world-space box and its node transform.

Shared by the fitment builder, the fitment validation and the tests. It is
stdlib-only and never writes: it reads the glTF JSON chunk, composes each node's
translation, quaternion rotation, scale or 4x4 matrix down its parent chain and
maps its POSITION accessor box through that matrix. A mesh is described by the
node name and the mesh name the file itself states, so nothing is renamed.
"""
from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import Any

IDENTITY = [1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0]


def mat_mul(a: list[float], b: list[float]) -> list[float]:
    """Multiply two row-major 4x4 matrices."""
    return [sum(a[r * 4 + k] * b[k * 4 + c] for k in range(4)) for r in range(4) for c in range(4)]


def node_matrix(node: dict[str, Any]) -> list[float]:
    """The local transform of a glTF node as a row-major 4x4 matrix."""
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
    return [
        sx, 0.0, 0.0, tx,
        0.0, sy, 0.0, ty,
        0.0, 0.0, sz, tz,
        0.0, 0.0, 0.0, 1.0,
    ]


def transform_point(matrix: list[float], point: list[float]) -> list[float]:
    return [
        matrix[row * 4] * point[0] + matrix[row * 4 + 1] * point[1]
        + matrix[row * 4 + 2] * point[2] + matrix[row * 4 + 3]
        for row in range(3)
    ]


def gltf_document(path: Path) -> dict[str, Any] | None:
    try:
        data = path.read_bytes()
        if data[:4] != b"glTF":
            return None
        length, chunk_type = struct.unpack_from("<II", data, 12)
        if chunk_type != 0x4E4F534A:
            return None
        document = json.loads(data[20:20 + length].decode("utf-8").rstrip("\x00 "))
    except Exception:  # noqa: BLE001 - an unreadable file reports None, never raises
        return None
    return document if isinstance(document, dict) else None


def mesh_boxes(glb_path: Path) -> list[dict[str, Any]]:
    """Every mesh of a GLB with its world AABB, node name and mesh name.

    A mesh that carries no POSITION min/max is listed with ``bounds`` None, so a
    caller never mistakes "not measured" for "zero size".
    """
    document = gltf_document(glb_path)
    if document is None:
        return []
    accessors = document.get("accessors") or []
    meshes = document.get("meshes") or []
    nodes = document.get("nodes") or []
    out: list[dict[str, Any]] = []
    visited: set[int] = set()

    def corners(accessor: dict[str, Any], world: list[float]) -> tuple[list[float], list[float]] | None:
        if "min" not in accessor or "max" not in accessor:
            return None
        low = [float("inf")] * 3
        high = [float("-inf")] * 3
        for corner in range(8):
            local = [float(accessor["max"][axis]) if corner & (1 << axis)
                     else float(accessor["min"][axis]) for axis in range(3)]
            point = transform_point(world, local)
            for axis in range(3):
                low[axis] = min(low[axis], point[axis])
                high[axis] = max(high[axis], point[axis])
        return low, high

    def walk(index: int, parent: list[float]) -> None:
        if not (0 <= index < len(nodes)) or index in visited:
            return
        visited.add(index)
        node = nodes[index]
        world = mat_mul(parent, node_matrix(node))
        mesh_index = node.get("mesh")
        if isinstance(mesh_index, int) and 0 <= mesh_index < len(meshes):
            mesh = meshes[mesh_index]
            low = [float("inf")] * 3
            high = [float("-inf")] * 3
            found = False
            for primitive in mesh.get("primitives") or []:
                accessor_index = (primitive.get("attributes") or {}).get("POSITION")
                if not isinstance(accessor_index, int) or not (0 <= accessor_index < len(accessors)):
                    continue
                box = corners(accessors[accessor_index], world)
                if box is None:
                    continue
                for axis in range(3):
                    low[axis] = min(low[axis], box[0][axis])
                    high[axis] = max(high[axis], box[1][axis])
                found = True
            out.append({
                "node_index": index,
                "node_name": node.get("name"),
                "mesh_index": mesh_index,
                "name": mesh.get("name") or node.get("name") or f"mesh_{mesh_index}",
                "bounds": (low, high) if found else None,
                "world_matrix": world,
            })
        for child in node.get("children") or []:
            if isinstance(child, int):
                walk(child, world)

    scenes = document.get("scenes") or []
    roots: list[int] = []
    if scenes:
        for scene in scenes:
            roots += [i for i in (scene.get("nodes") or []) if isinstance(i, int)]
    else:
        children = {c for node in nodes for c in (node.get("children") or []) if isinstance(c, int)}
        roots = [i for i in range(len(nodes)) if i not in children]
    for root in roots:
        walk(root, IDENTITY)
    return out


def union_bounds(boxes: list[tuple[list[float], list[float]]]) -> tuple[list[float], list[float]] | None:
    if not boxes:
        return None
    low = [float("inf")] * 3
    high = [float("-inf")] * 3
    for one_low, one_high in boxes:
        for axis in range(3):
            low[axis] = min(low[axis], one_low[axis])
            high[axis] = max(high[axis], one_high[axis])
    return low, high


def size_of(bounds: tuple[list[float], list[float]]) -> list[float]:
    return [bounds[1][axis] - bounds[0][axis] for axis in range(3)]


def centre_of(bounds: tuple[list[float], list[float]]) -> list[float]:
    return [(bounds[1][axis] + bounds[0][axis]) / 2 for axis in range(3)]
