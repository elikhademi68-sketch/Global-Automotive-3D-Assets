"""Phase 5.2 platform data tests: the system dimension, the exploded hierarchies
and the normalized entity graph (Workstream B and the data architecture)."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "07_TOOLS_AND_CONVERSION" / "Intelligence"))
import schema_validator  # noqa: E402
from build_phase5_2_graph import entity_ids  # noqa: E402
from systems_taxonomy import SYSTEM_IDS, classify_asset  # noqa: E402

REQUIRED_SYSTEMS = {"engine", "transmission", "drivetrain", "suspension", "steering", "braking",
                     "electrical", "cooling", "exhaust", "fuel", "hvac", "body", "chassis", "fasteners",
                     "workshop"}


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


class SystemsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.index = load(ROOT / "ASSET_INDEX.json") or {}
        cls.asset_ids = {str(a.get("asset_id")) for a in cls.index.get("assets") or []}
        cls.components: list[dict] = []
        for path in sorted((DATA / "components").glob("*.json")):
            for record in (load(path) or {}).get("assets") or []:
                if isinstance(record, dict):
                    cls.components.append(record)
        cls.systems = load(DATA / "systems" / "index.json") or {}

    def test_the_systems_document_has_the_required_keys(self) -> None:
        self.assertIsInstance(self.systems, dict, "data/systems/index.json is missing")
        for key in ("schema_version", "counts", "systems", "assets", "rules"):
            self.assertIn(key, self.systems, f"data/systems/index.json has no {key}")
        self.assertEqual(self.systems["schema_version"], "1.0")
        self.assertEqual(self.systems["counts"]["systems"], len(self.systems["systems"]))

    def test_the_expanded_taxonomy_names_the_systems(self) -> None:
        named = {s["system"] for s in self.systems.get("systems") or []}
        self.assertEqual(named, REQUIRED_SYSTEMS)
        self.assertEqual(set(SYSTEM_IDS), REQUIRED_SYSTEMS)
        for system in self.systems["systems"]:
            self.assertTrue(system.get("title"), system["system"])
            self.assertEqual(system["asset_count"], len(system["asset_ids"]), system["system"])
            self.assertEqual(system["asset_count"], sum((system.get("by_category") or {}).values()), system["system"])
        self.assertGreater(self.systems["counts"]["assigned"], 0)

    def test_every_component_asset_is_assigned_to_exactly_one_system(self) -> None:
        assigned = self.systems.get("assets") or {}
        component_ids = {str(r.get("asset_id")) for r in self.components}
        self.assertEqual(set(assigned), component_ids)
        listed = []
        for system in self.systems["systems"]:
            listed.extend(system["asset_ids"])
        self.assertEqual(sorted(listed), sorted(component_ids), "a component asset is listed twice or missing")
        self.assertEqual(len(assigned), self.systems["counts"]["assigned"])
        self.assertEqual(self.systems["counts"]["component_assets"], len(self.components))

    def test_the_drivetrain_override_moves_differential_and_drive_shaft_parts(self) -> None:
        drivetrain = next(s for s in self.systems["systems"] if s["system"] == "drivetrain")
        self.assertEqual(drivetrain["component_categories"], ["Transmission_Components"])
        self.assertGreater(drivetrain["asset_count"], 0)
        for asset_id in drivetrain["asset_ids"]:
            record = next(r for r in self.components if str(r.get("asset_id")) == asset_id)
            self.assertIn(record.get("subcategory"), {"differentials", "drive_shafts"}, asset_id)
        self.assertTrue(drivetrain["subcategory_overrides"])

    def test_every_assignment_records_the_rule_that_decided_it(self) -> None:
        for system in self.systems["systems"]:
            for asset_id in system["asset_ids"]:
                self.assertIn(asset_id, self.asset_ids, "a system names an asset that is not stored")
        for record in self.components:
            result = classify_asset(str(record.get("category") or ""), record.get("subcategory"))
            self.assertIn(result["system"], REQUIRED_SYSTEMS, str(record.get("asset_id")))
            self.assertIn(result["rule_id"], {"category_default", "subcategory_override"})
            self.assertNotEqual(result["rule_id"], "unassigned", f"{record.get('asset_id')} has no system")
            self.assertEqual(self.systems["assets"][str(record["asset_id"])], result["system"])

    def test_an_unmapped_category_stays_unassigned_rather_than_guessed(self) -> None:
        result = classify_asset("No_Such_Category", None)
        self.assertIsNone(result["system"])
        self.assertEqual(result["rule_id"], "unassigned")


class HierarchiesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.hierarchies = load(DATA / "exploded" / "hierarchies.json") or {}
        cls.exploded_index = load(DATA / "exploded" / "index.json") or {}
        cls.exploded_ids = {str(e.get("asset_id")) for e in cls.exploded_index.get("assets") or []}

    def test_every_exploded_assembly_has_a_hierarchy_record(self) -> None:
        assemblies = self.hierarchies.get("assemblies") or {}
        self.assertEqual(set(assemblies), self.exploded_ids)
        self.assertEqual(self.hierarchies["counts"]["assemblies"], len(self.exploded_ids))
        for asset_id, entry in assemblies.items():
            self.assertFalse(entry.get("unreadable"), asset_id)
            self.assertEqual(entry["node_count"], len(entry["nodes"]), asset_id)
        self.assertEqual(sum(e["node_count"] for e in assemblies.values()), self.hierarchies["counts"]["nodes"])

    def test_every_child_and_parent_reference_resolves(self) -> None:
        for asset_id, entry in (self.hierarchies.get("assemblies") or {}).items():
            ids = {n["component_id"] for n in entry["nodes"]}
            self.assertEqual(len(ids), entry["node_count"], f"{asset_id}: duplicate component id")
            self.assertEqual(entry["orphan_parent_refs"], [], f"{asset_id}: an orphan parent reference")
            self.assertFalse(entry["cycle_detected"], f"{asset_id}: a parent cycle")
            for node in entry["nodes"]:
                for child in node["children"]:
                    self.assertIn(child, ids, f"{asset_id}: child {child} is not a node")
                if node["parent_id"] is not None:
                    self.assertIn(node["parent_id"], ids, f"{asset_id}: parent does not resolve")
                self.assertGreaterEqual(node["level"], 0, asset_id)
                self.assertGreaterEqual(node["subtree_size"], 1, asset_id)

    def test_the_levels_agree_with_the_parents_and_the_children(self) -> None:
        for asset_id, entry in (self.hierarchies.get("assemblies") or {}).items():
            by_id = {n["component_id"]: n for n in entry["nodes"]}
            for node in entry["nodes"]:
                if node["parent_id"] is None:
                    self.assertEqual(node["level"], 0, f"{asset_id}: a root must be at level 0")
                else:
                    self.assertEqual(node["level"], by_id[node["parent_id"]]["level"] + 1,
                                     f"{asset_id}: level is not the parent's level plus one")
                for child in node["children"]:
                    self.assertEqual(by_id[child]["parent_id"], node["component_id"], asset_id)
            levels = {n["level"] for n in entry["nodes"]}
            self.assertEqual(entry["max_depth"], max(levels), asset_id)
            self.assertEqual(sum(level["nodes"] for level in entry["levels"]), entry["node_count"], asset_id)
            self.assertEqual(sum(1 for n in entry["nodes"] if n["parent_id"] is None), entry["root_count"], asset_id)

    def test_the_component_groups_are_root_subtrees_with_more_than_one_node(self) -> None:
        for asset_id, entry in (self.hierarchies.get("assemblies") or {}).items():
            roots = {n["component_id"] for n in entry["nodes"] if n["parent_id"] is None}
            for group in entry["component_groups"]:
                self.assertIn(group["root_component_id"], roots, asset_id)
                self.assertGreater(group["size"], 1, asset_id)
            self.assertEqual(entry["component_group_count"], len(entry["component_groups"]), asset_id)
        counts = self.hierarchies["counts"]
        self.assertEqual(counts["component_groups"],
                         sum(len(e["component_groups"]) for e in self.hierarchies["assemblies"].values()))

    def test_a_two_level_record_is_recognised_and_a_flat_one_is_not(self) -> None:
        cans = [e for e in self.hierarchies["assemblies"].values() if e["max_depth"] >= 1]
        self.assertGreater(len(cans), 0, "no record has a parent/child level")
        self.assertEqual(self.hierarchies["counts"]["assemblies_with_children"], len(cans))


class GraphTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.index = load(DATA / "graph" / "index.json") or {}
        cls.edges = load(DATA / "graph" / "edges.json") or {}
        cls.schema = load(ROOT / "schemas" / "entity_graph.schema.json")
        cls.known = entity_ids()

    def test_the_graph_documents_match_their_schema(self) -> None:
        self.assertIsNotNone(self.schema, "schemas/entity_graph.schema.json is missing")
        errors = schema_validator.check(self.index, self.schema)
        self.assertEqual(errors, [], "; ".join(errors[:5]))
        self.assertEqual(self.edges.get("schema_version"), "1.0")
        self.assertEqual(self.edges.get("count"), len(self.edges.get("edges") or []))

    def test_every_edge_endpoint_exists_in_the_source_data(self) -> None:
        types = {int(t["code"]): (str(t["from"]), str(t["to"])) for t in self.index.get("edge_types") or []}
        unknown = []
        for edge in self.edges.get("edges") or []:
            self.assertEqual(len(edge), 3, f"edge is not [type, from, to]: {edge}")
            code, source, target = int(edge[0]), str(edge[1]), str(edge[2])
            source_type, target_type = types[code]
            if source not in self.known.get(source_type, set()):
                unknown.append(f"{code}: {source} is not a {source_type}")
            if target not in self.known.get(target_type, set()):
                unknown.append(f"{code}: {target} is not a {target_type}")
        self.assertEqual(unknown[:10], [], f"{len(unknown)} edge endpoints do not resolve")

    def test_the_edge_and_entity_counts_are_computed_from_the_edges(self) -> None:
        counts = self.index.get("counts") or {}
        self.assertEqual(counts["edges"], len(self.edges.get("edges") or []))
        for edge_type in self.index.get("edge_types") or []:
            actual = sum(1 for e in self.edges.get("edges") or [] if int(e[0]) == int(edge_type["code"]))
            self.assertEqual(edge_type["count"], actual, f"edge type {edge_type['name']}: count")
        self.assertEqual(sum(counts["edges_by_type"].values()), counts["edges"])
        self.assertEqual(sum(counts["entities_by_type"].values()), counts["entities"])
        self.assertEqual(counts["entities"], sum(int(e["count"]) for e in self.index.get("entity_types") or []))

    def test_the_id_scheme_names_every_entity_type(self) -> None:
        scheme = self.index.get("id_scheme") or {}
        entity_types = {e["type"] for e in self.index.get("entity_types") or []}
        self.assertEqual(set(scheme), entity_types)
        for kind, pattern in scheme.items():
            self.assertIn("<", pattern, f"{kind}: the id scheme pattern has no variable part")

    def test_the_graph_carries_the_chain_from_manufacturer_to_evidence(self) -> None:
        names = {t["name"] for t in self.index.get("edge_types") or []}
        for name in ("manufacturer_has_brand", "brand_offers_vehicle", "vehicle_has_generation",
                     "generation_has_model_year", "model_year_has_configuration", "configuration_covers_system",
                     "system_generic_asset", "asset_has_exploded_assembly", "assembly_contains_component",
                     "asset_has_oem_identification", "asset_has_compatibility_assessment"):
            self.assertIn(name, names)
        counts = self.index.get("counts", {}).get("edges_by_type", {})
        self.assertGreater(counts.get("system_generic_asset", 0), 0)
        self.assertGreater(counts.get("asset_has_oem_identification", 0), 0)
        self.assertGreater(counts.get("asset_has_compatibility_assessment", 0), 0)

    def test_the_graph_records_the_schema_version_of_every_source_document(self) -> None:
        sources = {s["document"]: s["schema_version"] for s in self.index.get("sources") or []}
        for document in ("ASSET_INDEX.json", "data/systems/index.json", "data/oem/index.json",
                         "data/compatibility/engine.json", "data/exploded/hierarchies.json"):
            self.assertIn(document, sources)
            self.assertEqual(sources[document], "1.0", document)


if __name__ == "__main__":
    unittest.main()
