"""Schema version registry and migration tests (Phase 5.2).

Every committed document must carry the current schema version this code knows,
and the migration framework must upgrade an older document deterministically.
"""
from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "07_TOOLS_AND_CONVERSION" / "Intelligence"))
import schema_migrations as migrations  # noqa: E402

DOCUMENTS = {
    "asset_index": ROOT / "ASSET_INDEX.json",
    "components": ROOT / "data" / "components",
    "compatibility": ROOT / "data" / "compatibility" / "index.json",
    "compatibility_engine": ROOT / "data" / "compatibility" / "engine.json",
    "oem_identification": ROOT / "data" / "oem" / "identifications.json",
    "oem_index": ROOT / "data" / "oem" / "index.json",
    "systems": ROOT / "data" / "systems" / "index.json",
    "mechanical_validation": ROOT / "data" / "mechanical" / "validation.json",
    "exploded_hierarchies": ROOT / "data" / "exploded" / "hierarchies.json",
    "entity_graph": ROOT / "data" / "graph" / "index.json",
    "graph_edges": ROOT / "data" / "graph" / "edges.json",
    "release_inventory": ROOT / "data" / "acquisition" / "release_inventory.json",
    "release_downloads": ROOT / "data" / "acquisition" / "release_downloads.json",
    "quality_audit_phase5_2": ROOT / "data" / "quality" / "audit_phase5_2.json",
    "exploded_coverage": ROOT / "data" / "exploded" / "coverage.json",
    "exploded_index": ROOT / "data" / "exploded" / "index.json",
    "hierarchy": ROOT / "data" / "hierarchy" / "index.json",
    "iran_vehicles": ROOT / "data" / "iran_vehicles" / "index.json",
}


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


class SchemaVersionTest(unittest.TestCase):
    def test_every_committed_document_carries_the_current_version(self) -> None:
        for kind, path in DOCUMENTS.items():
            if path.is_dir():
                for component_file in sorted(path.glob("*.json")):
                    problems = migrations.check_document("component", load(component_file) or {})
                    self.assertEqual(problems, [], f"{component_file.name}: {problems}")
                continue
            doc = load(path)
            self.assertIsInstance(doc, dict, f"{path} is missing or unreadable")
            problems = migrations.check_document(kind, doc)
            self.assertEqual(problems, [], f"{kind}: {problems}")

    def test_every_document_kind_has_a_current_version(self) -> None:
        for kind in DOCUMENTS:
            if kind == "components":
                continue  # a directory of component documents, checked file by file above
            self.assertIn(kind, migrations.DOCUMENT_VERSIONS, kind)
        for kind, version in migrations.DOCUMENT_VERSIONS.items():
            self.assertRegex(version, r"^\d+\.\d+$", kind)

    def test_the_committed_validation_document_is_already_at_the_current_version(self) -> None:
        doc = load(ROOT / "data" / "mechanical" / "validation.json")
        self.assertIsNotNone(doc)
        migrated = migrations.migrate("mechanical_validation", doc)
        self.assertEqual(migrated["schema_version"], doc["schema_version"])
        self.assertEqual(migrated["counts"], doc["counts"])
        self.assertEqual(sorted(migrated["assemblies"]), sorted(doc["assemblies"]))
        self.assertIsNot(migrated, doc, "migrate must not return the input object")


class MigrationTest(unittest.TestCase):
    def v1_0_document(self) -> dict:
        return {
            "schema_version": "1.0",
            "assemblies": {
                "G3D-TEST-1": {"asset_id": "G3D-TEST-1", "structural": True, "visual": True},
                "G3D-TEST-2": {"asset_id": "G3D-TEST-2", "structural": False, "visual": False},
            },
        }

    def test_the_mechanical_validation_migration_upgrades_the_four_states(self) -> None:
        doc = self.v1_0_document()
        before = copy.deepcopy(doc)
        upgraded = migrations.migrate("mechanical_validation", doc)
        self.assertEqual(doc, before, "the input document must not be modified")
        self.assertEqual(upgraded["schema_version"], "1.1")
        states = upgraded["assemblies"]["G3D-TEST-1"]["states"]
        self.assertEqual(states, {"STRUCTURALLY_VALID": True, "VISUALLY_EXPLODED": True,
                                  "SEMANTICALLY_CLASSIFIED": False, "MECHANICALLY_VERIFIED": False})
        self.assertNotIn("structural", upgraded["assemblies"]["G3D-TEST-1"])
        self.assertEqual(upgraded["counts"]["assemblies_validated"], 2)
        self.assertEqual(upgraded["counts"]["states"]["STRUCTURALLY_VALID"], 1)
        self.assertIn("states_are_not_interchangeable", upgraded)
        self.assertEqual(upgraded["migrated_from"], "1.0")

    def test_the_migration_is_idempotent(self) -> None:
        once = migrations.migrate("mechanical_validation", self.v1_0_document())
        twice = migrations.migrate("mechanical_validation", once)
        self.assertEqual(once, twice, "a current document must migrate to itself")

    def test_the_migration_only_claims_the_two_states_v1_0_recorded(self) -> None:
        upgraded = migrations.migrate("mechanical_validation", self.v1_0_document())
        for record in upgraded["assemblies"].values():
            self.assertFalse(record["states"]["MECHANICALLY_VERIFIED"],
                             "v1.0 recorded no mechanical evidence, so the state cannot be true")
            self.assertFalse(record["states"]["SEMANTICALLY_CLASSIFIED"])

    def test_a_version_newer_than_known_is_refused(self) -> None:
        doc = self.v1_0_document()
        doc["schema_version"] = "9.0"
        with self.assertRaises(migrations.MigrationError):
            migrations.migrate("mechanical_validation", doc)

    def test_an_unknown_kind_or_a_missing_version_is_refused(self) -> None:
        with self.assertRaises(migrations.MigrationError):
            migrations.migrate("no_such_kind", {"schema_version": "1.0"})
        with self.assertRaises(migrations.MigrationError):
            migrations.migrate("systems", {"assets": {}})
        with self.assertRaises(migrations.MigrationError):
            migrations.migrate("mechanical_validation", {"schema_version": "0.9"})

    def test_an_unknown_older_version_has_no_path(self) -> None:
        doc = self.v1_0_document()
        doc["schema_version"] = "0.5"
        with self.assertRaises(migrations.MigrationError):
            migrations.migrate("mechanical_validation", doc)

    def test_the_registry_has_no_migration_that_loops(self) -> None:
        for kind in migrations.DOCUMENT_VERSIONS:
            current = migrations.DOCUMENT_VERSIONS[kind]
            self.assertEqual(migrations.migration_path(kind, current, current), [], kind)
        for key in migrations.MIGRATIONS:
            self.assertEqual(key[0], "mechanical_validation")
            self.assertEqual(key[1], "1.0")
            self.assertEqual(key[2], "1.1")


if __name__ == "__main__":
    unittest.main()
