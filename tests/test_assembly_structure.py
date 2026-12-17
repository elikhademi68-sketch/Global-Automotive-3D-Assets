"""Assembly structure tests: every exploded record follows the assembly schema.

Standard library only. Run with: python3 -m unittest discover -s tests
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPLODED_DIR = ROOT / "06_METADATA" / "Exploded_Views"
REQUIRED_RECORD_KEYS = ["schema_version", "assembly_id", "asset_id", "source",
                        "units", "components", "exploded_layout"]
REQUIRED_COMPONENT_KEYS = ["component_id", "name", "parent_id", "local_position",
                           "local_rotation", "local_scale", "assembly_hierarchy",
                           "exploded_position", "evidence"]


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


class AssemblyStructureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.index = load(ROOT / "ASSET_INDEX.json") or {}
        cls.asset_ids = {str(a.get("asset_id")) for a in cls.index.get("assets") or []}
        cls.paths = sorted(EXPLODED_DIR.glob("*_exploded_assembly.json"))
        cls.records = [(path, load(path) or {}) for path in cls.paths]

    def test_exploded_views_are_recorded(self) -> None:
        self.assertGreater(len(self.paths), 0, "no exploded assembly record exists")

    def test_every_record_has_the_required_keys(self) -> None:
        for path, record in self.records:
            missing = [key for key in REQUIRED_RECORD_KEYS if key not in record]
            self.assertEqual(missing, [], f"{path.name}: missing {missing}")

    def test_every_record_points_at_a_stored_asset(self) -> None:
        for path, record in self.records:
            self.assertIn(str(record.get("asset_id")), self.asset_ids,
                          f"{path.name}: unknown asset {record.get('asset_id')}")
            self.assertEqual(record.get("assembly_id"), f"{record.get('asset_id')}-EXPLODED",
                             f"{path.name}: assembly id")

    def test_the_source_block_matches_the_glb(self) -> None:
        for path, record in self.records:
            source = record.get("source") or {}
            for key in ("local_path", "gltf_version", "node_count", "mesh_count"):
                self.assertIn(key, source, f"{path.name}: source.{key}")
            glb = ROOT / str(source.get("local_path") or "")
            self.assertTrue(glb.is_file(), f"{path.name}: {source.get('local_path')}")
            self.assertEqual(source.get("node_count"), len(record.get("components") or []),
                             f"{path.name}: node_count")

    def test_the_exploded_layout_is_computed_not_claimed(self) -> None:
        for path, record in self.records:
            layout = record.get("exploded_layout") or {}
            self.assertEqual(layout.get("basis"), "computed_radial_from_assembly_centre",
                             f"{path.name}: basis")
            self.assertIs(layout.get("mechanical_relationship_claimed"), False, f"{path.name}")
            self.assertEqual(len(layout.get("assembly_centre") or []), 3, f"{path.name}")
            self.assertGreater(float(layout.get("assembly_diagonal") or 0), 0, f"{path.name}")
            self.assertGreater(float(layout.get("offset_factor") or 0), 0, f"{path.name}")

    def test_every_component_has_the_required_fields(self) -> None:
        for path, record in self.records:
            for component in record.get("components") or []:
                missing = [key for key in REQUIRED_COMPONENT_KEYS if key not in component]
                self.assertEqual(missing, [], f"{path.name}: {component.get('name')} missing {missing}")
                self.assertEqual(len(component.get("local_position") or []), 3, path.name)
                self.assertEqual(len(component.get("local_scale") or []), 3, path.name)
                self.assertEqual(len(component.get("local_rotation") or []), 4, path.name)
                self.assertEqual(len(component.get("exploded_position") or []), 3, path.name)
                self.assertIs(component.get("mechanical_relationship_claimed"), False, path.name)

    def test_component_parents_and_hierarchies_resolve(self) -> None:
        for path, record in self.records:
            components = record.get("components") or []
            ids = {str(c.get("component_id")) for c in components}
            self.assertEqual(len(ids), len(components), f"{path.name}: duplicate component id")
            for component in components:
                parent = component.get("parent_id")
                if parent is not None:
                    self.assertIn(str(parent), ids, f"{path.name}: unknown parent {parent}")
                hierarchy = component.get("assembly_hierarchy") or []
                for ancestor in hierarchy:
                    self.assertIn(str(ancestor), ids, f"{path.name}: unknown ancestor {ancestor}")
                self.assertTrue(hierarchy, f"{path.name}: empty assembly_hierarchy")
                self.assertEqual(str(hierarchy[-1]),
                                 str(component.get("component_id")),
                                 f"{path.name}: hierarchy does not end at the component")

    def test_a_record_is_only_built_from_a_glb_in_the_tree(self) -> None:
        for path, record in self.records:
            source = record.get("source") or {}
            glb = str(source.get("local_path") or "")
            self.assertTrue(glb.startswith("05_GLB_ASSETS/"), f"{path.name}: {glb}")

    def test_every_complete_vehicle_in_the_tree_has_a_record(self) -> None:
        coverage = load(ROOT / "data" / "exploded" / "coverage.json") or {}
        in_tree = {str(a.get("asset_id")): a for a in self.index.get("assets") or []
                   if a.get("asset_type") == "complete_vehicle"
                   and str(a.get("download_status") or "") == "downloaded"}
        covered: set[str] = set()
        skipped: set[str] = set()
        for record in coverage.get("records") or []:
            status = record.get("status")
            asset_id = str(record.get("asset_id"))
            if status == "skipped_single_node":
                # A skip is only allowed when the GLB really has one reachable node.
                local = str((in_tree.get(asset_id) or {}).get("local_path") or "")
                self.assertTrue(local, f"{asset_id}: no local_path")
                reachable = self.reachable_nodes_of(ROOT / local)
                self.assertEqual(len(reachable), 1,
                                 f"{asset_id}: skipped as single node, {len(reachable)} reachable nodes")
                skipped.add(asset_id)
                continue
            if status not in ("built", "existing"):
                continue
            path = ROOT / str(record.get("metadata_path") or "")
            self.assertTrue(path.is_file(), f"{asset_id}: {record.get('metadata_path')}")
            built = load(path) or {}
            self.assertEqual(str(built.get("asset_id")), asset_id, f"{path.name}: asset id")
            covered.add(asset_id)
        self.assertEqual(sorted(set(in_tree) - covered - skipped), [],
                         "a complete vehicle whose GLB is in the tree has no exploded record")

    @staticmethod
    def reachable_nodes_of(path: Path) -> list:
        """The node indices reachable from the glTF scene roots, as the builder walks them."""
        import sys

        tools = ROOT / "07_TOOLS_AND_CONVERSION" / "GLB_Optimization"
        if str(tools) not in sys.path:
            sys.path.insert(0, str(tools))
        from exploded_view_builder import read_gltf_json  # noqa: E402

        doc = read_gltf_json(path)
        nodes = doc.get("nodes") or []
        roots = [i for scene in doc.get("scenes") or []
                 for i in scene.get("nodes") or [] if isinstance(i, int)]
        if not roots:
            children = {c for n in nodes for c in (n.get("children") or [])}
            roots = [i for i in range(len(nodes)) if i not in children]
        seen: set[int] = set()
        stack = list(roots)
        while stack:
            index = stack.pop()
            if index in seen or index >= len(nodes):
                continue
            seen.add(index)
            stack.extend(c for c in nodes[index].get("children") or [] if isinstance(c, int))
        return sorted(seen)

    def test_the_coverage_file_lists_every_complete_vehicle(self) -> None:
        coverage = load(ROOT / "data" / "exploded" / "coverage.json") or {}
        complete = sorted(str(a.get("asset_id")) for a in self.index.get("assets") or []
                          if a.get("asset_type") == "complete_vehicle")
        listed = sorted(str(r.get("asset_id")) for r in coverage.get("records") or [])
        self.assertEqual(listed, complete)
        counts = coverage.get("counts") or {}
        self.assertEqual(counts.get("complete_vehicles"), len(complete))


if __name__ == "__main__":
    unittest.main()
