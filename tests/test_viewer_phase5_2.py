"""Viewer tests for Phase 5.2 (Workstream F): the new controls, the new data it
reads, the entity kinds, the reliable node reference and the transform reset."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VIEWER = ROOT / "viewer" / "index.html"
DATA = ROOT / "data"

NEW_DATA_PATHS = [
    "../data/systems/index.json",
    "../data/oem/index.json",
    "../data/mechanical/validation.json",
    "../data/compatibility/engine.json",
]

NEW_CONTROLS = [
    "system", "entityBadge", "dataConfidence", "oemIdentification", "compatibilityEngine",
    "assemblyInfo", "showAllComponents", "hideAllComponents", "isolateComponent",
    "resetTransforms", "resetView", "componentTree", "componentPanel",
]


class ViewerPhase52Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.source = VIEWER.read_text(encoding="utf-8")

    def test_the_new_controls_exist(self) -> None:
        for element_id in NEW_CONTROLS:
            self.assertIn(f'id="{element_id}"', self.source, f"missing control {element_id}")

    def test_the_viewer_reads_the_new_data_files_and_they_exist(self) -> None:
        for rel in NEW_DATA_PATHS:
            self.assertIn(f"'{rel}'", self.source, f"the viewer no longer reads {rel}")
            path = (VIEWER.parent / rel).resolve()
            self.assertTrue(path.is_file(), f"{rel} is missing")
        for name in ("systems", "oem", "mechanical", "engine"):
            self.assertIn(f"state.dataFiles.{name} =", self.source, f"dataFiles.{name} is not tracked")

    def test_the_viewer_separates_the_four_entity_kinds(self) -> None:
        for label in ("complete vehicle", "individual component", "exploded assembly", "component assembly"):
            self.assertIn(label, self.source, f"the viewer does not name the entity kind {label!r}")
        self.assertIn("function entityKindOf", self.source)
        self.assertIn("function assemblyKindOf", self.source)

    def test_the_viewer_filters_by_mechanical_system_and_shares_it_in_the_url(self) -> None:
        self.assertIn("filters.system", self.source)
        self.assertIn("params.set(key", self.source)
        self.assertIn("'system'", self.source)
        self.assertIn("filters.system = params.get('system')", self.source)
        self.assertIn("systemsDoc", self.source)
        self.assertIn("data/systems/index.json", self.source)

    def test_the_exploded_match_uses_the_gltf_node_reference_before_the_name(self) -> None:
        self.assertIn("associations", self.source, "the parser's node associations are not used")
        self.assertIn("typeof assoc.nodes === 'number'", self.source,
                      "the parser's association node index (assoc.nodes) is not read")
        self.assertIn("function componentIndexFor", self.source)
        self.assertIn("matchedByIndex", self.source)
        self.assertIn("name_occurrence", self.source)
        self.assertIn("'gltf_node_index'", self.source)
        self.assertLess(self.source.index("componentIndexFor(o)"), self.source.index("matchedByName += 1"),
                        "the node index must be tried before the name fallback")

    def test_the_viewer_preserves_the_original_transforms_and_can_reset_them(self) -> None:
        for marker in ("originalTransforms", "function resetTransforms", "function resetView",
                       "function frameObject", "function setMeshVisible", "function isolateComponent"):
            self.assertIn(marker, self.source, f"missing {marker}")
        self.assertIn("object.quaternion.copy(original.quaternion)", self.source)
        self.assertIn("object.scale.copy(original.scale)", self.source)

    def test_the_component_tree_is_built_from_the_record_hierarchy(self) -> None:
        self.assertIn("function renderComponentTree", self.source)
        self.assertIn("function selectComponent", self.source)
        self.assertIn("assembly_hierarchy", self.source)
        self.assertIn("state.componentTree", self.source)
        self.assertIn("mechanical_relationship_claimed", self.source)

    def test_the_oem_and_engine_panels_display_the_recorded_evidence(self) -> None:
        for marker in ("function renderOemIdentification", "function renderCompatibilityEngine",
                       "function renderDataConfidence", "evidence_trail", "confidence_score",
                       "oem_part_numbers", "no OEM part number", "Missing data"):
            self.assertIn(marker, self.source, f"missing {marker}")

    def test_the_new_api_hooks_are_exposed(self) -> None:
        for marker in ("selectComponent:", "setComponentVisible:", "isolateComponent:",
                       "resetTransforms,", "resetView,", "showAllComponents,", "hideAllComponents,"):
            self.assertIn(marker, self.source, f"the viewer API does not expose {marker}")

    def test_a_loaded_asset_through_the_api_matches_the_committed_systems_document(self) -> None:
        systems = json.loads((DATA / "systems" / "index.json").read_text(encoding="utf-8"))
        self.assertIn("assets", systems)
        index = json.loads((ROOT / "ASSET_INDEX.json").read_text(encoding="utf-8"))
        complete = [a for a in index["assets"] if a.get("asset_type") == "complete_vehicle"]
        # A complete vehicle has no component record, so it has no system assignment: the
        # system map covers the component assets only.
        for vehicle in complete[:20]:
            self.assertNotIn(vehicle["asset_id"], systems["assets"], vehicle["asset_id"])


if __name__ == "__main__":
    unittest.main()
