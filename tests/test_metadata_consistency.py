"""Metadata consistency tests across the derived intelligence data and the index.

Standard library only. Run with: python3 -m unittest discover -s tests
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
REQUIRED_SYSTEMS = {"engine", "transmission", "suspension", "steering", "chassis",
                    "braking", "cooling", "electrical", "body", "hvac"}


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


class MetadataConsistencyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.index = load(ROOT / "ASSET_INDEX.json") or {}
        cls.assets = cls.index.get("assets") or []
        cls.asset_ids = {str(a.get("asset_id")) for a in cls.assets}
        cls.vehicles_index = load(DATA / "vehicles" / "index.json") or {}
        cls.vehicle_ids = {str(v.get("vehicle_id")) for v in cls.vehicles_index.get("vehicles") or []}
        cls.manufacturers_index = load(DATA / "manufacturers" / "index.json") or {}
        cls.manufacturer_ids = {str(m.get("id")) for m in cls.manufacturers_index.get("manufacturers") or []}
        cls.hierarchy = load(DATA / "hierarchy" / "index.json") or {}
        cls.compatibility = load(DATA / "compatibility" / "index.json") or {}
        cls.assemblies = load(DATA / "exploded" / "assemblies.json") or {}
        cls.exploded_index = load(DATA / "exploded" / "index.json") or {}
        cls.coverage = load(DATA / "exploded" / "coverage.json") or {}
        cls.vehicle_coverage = load(DATA / "exploded" / "vehicle_coverage.json") or {}

    def test_the_intelligence_files_exist(self) -> None:
        for name in (
            "hierarchy/index.json", "vehicles/index.json", "manufacturers/index.json",
            "compatibility/index.json", "compatibility/oem_cross_reference.json",
            "exploded/index.json", "exploded/assemblies.json", "exploded/coverage.json",
            "exploded/vehicle_coverage.json", "categories/index.json",
            "iran_vehicles/index.json", "provenance/sources.json", "provenance/asset_index.json",
            "discovery/missing_parts_candidates.json",
        ):
            self.assertTrue((DATA / name).is_file(), f"data/{name} is missing")

    def test_every_component_record_points_at_a_stored_asset(self) -> None:
        checked = 0
        for path in sorted((DATA / "components").glob("*.json")):
            doc = load(path) or {}
            for record in doc.get("assets") or []:
                checked += 1
                self.assertIn(str(record.get("asset_id")), self.asset_ids,
                              f"{path.name}: unknown asset id {record.get('asset_id')}")
                meta = ROOT / str(record.get("metadata_path") or "")
                self.assertTrue(meta.is_file(), f"{path.name}: missing {record.get('metadata_path')}")
                self.assertIn(record.get("compatibility_state"), {"A", "B", "C"}, path.name)
                self.assertTrue(str(record.get("compatibility_evidence") or "").strip(), path.name)
        self.assertGreater(checked, 0, "no component record found")

    def test_every_component_category_file_has_a_record(self) -> None:
        index = load(DATA / "categories" / "index.json") or {}
        for category in index.get("categories") or []:
            name = str(category.get("folder") or "")
            path = DATA / "components" / f"{name}.json"
            self.assertTrue(path.is_file(), f"data/components/{name}.json is missing")
            doc = load(path) or {}
            self.assertEqual(doc.get("asset_count"), version_count(category), name)

    def test_hierarchy_references_exist(self) -> None:
        counts = self.hierarchy.get("counts") or {}
        makers = self.hierarchy.get("manufacturers") or []
        self.assertEqual(counts.get("manufacturers"), len(makers))
        for maker in makers:
            self.assertIn(str(maker.get("node_id")), self.manufacturer_ids, "unknown manufacturer")
            for model in maker.get("models") or []:
                self.assertIn(str(model.get("vehicle_id")), self.vehicle_ids, "unknown vehicle")
                for category in model.get("categories") or []:
                    path = ROOT / str(category.get("data_file") or "")
                    self.assertTrue(path.is_file(), f"missing {category.get('data_file')}")

    def test_compatibility_counts_and_states(self) -> None:
        records = self.compatibility.get("asset_records") or []
        counts = self.compatibility.get("counts") or {}
        self.assertEqual(counts.get("A"), sum(1 for r in records if r.get("state") == "A"))
        self.assertEqual(counts.get("B"), sum(1 for r in records if r.get("state") == "B"))
        self.assertEqual(counts.get("C"), sum(1 for r in records if r.get("state") == "C"))
        self.assertEqual(len(records), sum(int(counts.get(k, 0)) for k in "ABC"))
        for record in records:
            self.assertIn(str(record.get("asset_id")), self.asset_ids, "unknown asset")
            self.assertIn(record.get("state"), {"A", "B", "C"})
            self.assertTrue(str(record.get("evidence") or "").strip())

    def test_state_a_has_a_part_number_and_state_b_has_evidence(self) -> None:
        for record in self.compatibility.get("asset_records") or []:
            if record.get("state") == "A":
                self.assertTrue(str(record.get("oem_part_number") or "").strip(),
                                f"{record.get('asset_id')}: state A without a part number")
            if record.get("state") == "B":
                self.assertTrue(str(record.get("evidence") or "").strip(),
                                f"{record.get('asset_id')}: state B without evidence")

    def test_exploded_index_points_at_existing_records(self) -> None:
        assets = self.exploded_index.get("assets") or []
        self.assertEqual(self.exploded_index.get("count"), len(assets))
        for entry in assets:
            self.assertIn(str(entry.get("asset_id")), self.asset_ids, "unknown exploded asset")
            path = ROOT / str(entry.get("metadata_path") or "")
            self.assertTrue(path.is_file(), f"missing {entry.get('metadata_path')}")
            self.assertEqual(entry.get("positions_basis"), "computed_radial_from_assembly_centre")
            self.assertIs(entry.get("mechanical_relationship_claimed"), False)

    def test_assembly_coverage_names_every_required_system(self) -> None:
        systems = self.assemblies.get("systems") or []
        ids = {str(s.get("system")) for s in systems}
        self.assertEqual(REQUIRED_SYSTEMS - ids, set())
        self.assertEqual(len(systems), len(ids))
        for system in systems:
            self.assertEqual(system.get("state"), "no_evidence_backed_mechanical_assembly")
            for category in system.get("component_categories") or []:
                self.assertTrue((DATA / "components" / f"{category}.json").is_file(),
                                f"unknown category {category}")

    def test_vehicle_coverage_covers_every_vehicle_and_system(self) -> None:
        vehicles = self.vehicle_coverage.get("vehicles") or []
        self.assertEqual({str(v.get("vehicle_id")) for v in vehicles}, self.vehicle_ids)
        for vehicle in vehicles:
            systems = vehicle.get("systems") or []
            self.assertEqual({str(s.get("system")) for s in systems}, REQUIRED_SYSTEMS)
            self.assertEqual(vehicle.get("compatibility_state"), "C")

    def test_exploded_coverage_covers_every_complete_vehicle(self) -> None:
        complete = {str(a.get("asset_id")) for a in self.assets
                    if a.get("asset_type") == "complete_vehicle"}
        records = self.coverage.get("records") or []
        self.assertEqual({str(r.get("asset_id")) for r in records}, complete)
        for record in records:
            self.assertIn(record.get("status"), {
                "existing", "built", "skipped_release_asset", "skipped_single_node",
                "skipped_missing_file", "skipped_unreadable", "skipped_name_clash",
            })
            if record.get("status") in {"existing", "built"}:
                path = ROOT / str(record.get("metadata_path") or "")
                self.assertTrue(path.is_file(), f"missing {record.get('metadata_path')}")

    def test_iran_vehicles_index_is_the_priority_catalog(self) -> None:
        index = load(DATA / "iran_vehicles" / "index.json") or {}
        vehicles = index.get("vehicles") or []
        self.assertGreaterEqual(len(vehicles), 21)
        for vehicle in vehicles:
            self.assertEqual(vehicle.get("compatibility_state"), "C")
            self.assertTrue((DATA / "iran_vehicles" / f"{vehicle.get('vehicle_id')}.json").is_file())


def version_count(category: dict) -> int:
    return int(category.get("asset_count") or 0)


if __name__ == "__main__":
    unittest.main()
