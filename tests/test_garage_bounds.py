"""Tests for validate_garage.world_bounds: a conservative world-space AABB.

Each case writes a synthetic binary glTF with node transforms (translation,
quaternion rotation, scale, a 4x4 matrix, nested children and several meshes)
and checks the bounds that world_bounds() computes. Two further cases check that
the real garage GLBs agree with garage_spec.parts_bounds().
"""
from __future__ import annotations

import json
import math
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in ("Validation", "Garage", "GLB_Optimization"):
    sys.path.insert(0, str(ROOT / "07_TOOLS_AND_CONVERSION" / _path))
import garage_spec as spec  # noqa: E402
import validate_garage as vg  # noqa: E402


def write_glb(path: Path, document: dict) -> None:
    payload = json.dumps(document).encode("utf-8")
    payload += b" " * ((4 - len(payload) % 4) % 4)
    total = 12 + 8 + len(payload)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, total)
                     + struct.pack("<II", len(payload), 0x4E4F534A) + payload)


def node(mesh: int | None = None, translation=None, rotation=None, scale=None,
         children=None, matrix=None) -> dict:
    out: dict = {}
    if mesh is not None:
        out["mesh"] = mesh
    for key, value in (("translation", translation), ("rotation", rotation),
                       ("scale", scale), ("children", children), ("matrix", matrix)):
        if value is not None:
            out[key] = list(value)
    return out


def document(nodes: list[dict], boxes: list[tuple[list[float], list[float]]],
             primitives_of: list[list[int]] | None = None,
             scenes: list[list[int]] | None = None) -> dict:
    accessors = [{"componentType": 5126, "count": 8, "type": "VEC3", "min": low, "max": high}
                 for low, high in boxes]
    if primitives_of is None:
        primitives_of = [[i] for i in range(len(boxes))]
    meshes = [{"name": f"mesh{i}",
               "primitives": [{"attributes": {"POSITION": a}} for a in primes]}
              for i, primes in enumerate(primitives_of)]
    if scenes is None:
        children = {c for n in nodes for c in (n.get("children") or [])}
        roots = [i for i in range(len(nodes)) if i not in children]
        scenes = [roots]
    return {"asset": {"version": "2.0"}, "scene": 0,
            "scenes": [{"nodes": roots} for roots in scenes],
            "nodes": nodes, "meshes": meshes, "accessors": accessors}


class WorldBoundsTransformTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def bounds(self, doc: dict):
        path = self.dir / "case.glb"
        write_glb(path, doc)
        return vg.world_bounds(path)

    def assertBounds(self, bounds, low, high) -> None:
        self.assertIsNotNone(bounds)
        for axis in range(3):
            self.assertAlmostEqual(bounds[0][axis], low[axis], places=4, msg=f"low axis {axis}")
            self.assertAlmostEqual(bounds[1][axis], high[axis], places=4, msg=f"high axis {axis}")

    def test_translation(self) -> None:
        doc = document([node(0, translation=(2, 3, -4))], [([-0.5, -0.5, -0.5], [0.5, 0.5, 0.5])])
        self.assertBounds(self.bounds(doc), [1.5, 2.5, -4.5], [2.5, 3.5, -3.5])

    def test_scale(self) -> None:
        doc = document([node(0, scale=(2, 0.5, 3))], [([-0.5, -0.5, -0.5], [0.5, 0.5, 0.5])])
        self.assertBounds(self.bounds(doc), [-1.0, -0.25, -1.5], [1.0, 0.25, 1.5])

    def test_rotation_about_y(self) -> None:
        s = math.sin(math.pi / 4)
        c = math.cos(math.pi / 4)
        doc = document([node(0, rotation=(0, s, 0, c))], [([0, 0, 0], [2, 1, 1])])
        # A right-handed +90 deg turn about Y maps (x, y, z) to (z, y, -x).
        self.assertBounds(self.bounds(doc), [0, 0, -2], [1, 1, 0])

    def test_rotated_bounding_box_corners(self) -> None:
        s = math.sin(math.pi / 4)
        c = math.cos(math.pi / 4)
        doc = document([node(0, rotation=(0, 0, s, c))], [([0, 0, 0], [4, 1, 2])])
        self.assertBounds(self.bounds(doc), [-1, 0, 0], [0, 4, 2])

    def test_nested_node_transforms(self) -> None:
        doc = document([
            node(translation=(10, 0, 0), children=[1]),
            node(0, translation=(0, 5, 0)),
        ], [([-0.5, -0.5, -0.5], [0.5, 0.5, 0.5])])
        self.assertBounds(self.bounds(doc), [9.5, 4.5, -0.5], [10.5, 5.5, 0.5])

    def test_nested_rotation_then_translation(self) -> None:
        s = math.sin(math.pi / 4)
        c = math.cos(math.pi / 4)
        doc = document([
            node(rotation=(0, s, 0, c), children=[1]),
            node(0, translation=(2, 0, 0)),
        ], [([-0.5, -0.5, -0.5], [0.5, 0.5, 0.5])])
        self.assertBounds(self.bounds(doc), [-0.5, -0.5, -2.5], [0.5, 0.5, -1.5])

    def test_multiple_meshes_and_primitives(self) -> None:
        doc = document([
            node(0),
            node(1),
            node(2),
        ], [
            ([-0.5, -0.5, -0.5], [0.5, 0.5, 0.5]),
            ([4, -0.5, -0.5], [5, 0.5, 0.5]),
            ([-2, -3, -0.5], [-1, -1, 0.5]),
        ], primitives_of=[[0, 1], [2]])
        self.assertBounds(self.bounds(doc), [-2, -3, -0.5], [5, 0.5, 0.5])

    def test_negative_coordinates(self) -> None:
        doc = document([node(0, translation=(-5, -2, -3))], [([-0.5, -0.5, -0.5], [0.5, 0.5, 0.5])])
        self.assertBounds(self.bounds(doc), [-5.5, -2.5, -3.5], [-4.5, -1.5, -2.5])

    def test_matrix_node(self) -> None:
        matrix = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 1, 2, 3, 1]  # column-major translation (1, 2, 3)
        doc = document([node(0, matrix=matrix)], [([-0.5, -0.5, -0.5], [0.5, 0.5, 0.5])])
        self.assertBounds(self.bounds(doc), [0.5, 1.5, 2.5], [1.5, 2.5, 3.5])

    def test_orphan_node_outside_the_scene_is_ignored(self) -> None:
        doc = document([node(0), node(1, translation=(100, 0, 0))],
                       [([-0.5, -0.5, -0.5], [0.5, 0.5, 0.5])], scenes=[[0]])
        self.assertBounds(self.bounds(doc), [-0.5, -0.5, -0.5], [0.5, 0.5, 0.5])

    def test_accessor_without_min_max_returns_none(self) -> None:
        doc = document([node(0)], [([-0.5, -0.5, -0.5], [0.5, 0.5, 0.5])])
        del doc["accessors"][0]["min"]
        self.assertIsNone(self.bounds(doc))

    def test_not_a_glb_returns_none(self) -> None:
        path = self.dir / "plain.bin"
        path.write_bytes(b"not a glb file at all")
        self.assertIsNone(vg.world_bounds(path))

    def test_real_garage_glbs_match_the_spec_bounds(self) -> None:
        environment = ROOT / spec.GARAGE_ENVIRONMENT_ROOT
        checks: list[tuple[Path, list[float], list[float]]] = []
        room_glb = environment / "base_room" / "garage_room_shell_v1" / "garage_room_shell_v1.glb"
        room_low, room_high = spec.parts_bounds(spec.room_shell_parts())
        checks.append((room_glb, room_low, room_high))
        for equipment_id in ("air_hose_reel", "battery_charger", "two_post_lift",
                             "tyre_changer", "workbench"):
            entry = spec.EQUIPMENT[equipment_id]
            folder = {"oil_service": "oil_service", "electrical": "electrical", "mechanical": "mechanical",
                      "tuning": "tuning", "lighting": "lighting", "furniture": "furniture"}[entry["subcategory"]]
            path = environment / "garage_equipment" / folder / equipment_id / f"{equipment_id}.glb"
            low, high = spec.parts_bounds(entry["parts"])
            checks.append((path, low, high))
        for path, low, high in checks:
            bounds = vg.world_bounds(path)
            self.assertIsNotNone(bounds, msg=str(path))
            for axis in range(3):
                self.assertAlmostEqual(bounds[0][axis], low[axis], delta=0.02, msg=f"{path.name} low {axis}")
                self.assertAlmostEqual(bounds[1][axis], high[axis], delta=0.02, msg=f"{path.name} high {axis}")


if __name__ == "__main__":
    unittest.main()
