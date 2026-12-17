"""Mechanical validation tests (Phase 5.2, Workstream C): the four states are kept
apart and no assembly is promoted to a state its evidence does not support."""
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
from build_mechanical_validation import CHECKS, REQUIRED_COMPONENT_KEYS, REQUIRED_RECORD_KEYS  # noqa: E402

STATES = ["STRUCTURALLY_VALID", "VISUALLY_EXPLODED", "SEMANTICALLY_CLASSIFIED", "MECHANICALLY_VERIFIED"]


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


class MechanicalValidationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.doc = load(DATA / "mechanical" / "validation.json") or {}
        cls.schema = load(ROOT / "schemas" / "mechanical_validation.schema.json") or {}
        cls.assemblies = cls.doc.get("assemblies") or {}
        cls.exploded_index = load(DATA / "exploded" / "index.json") or {}
        cls.exploded_ids = {str(e.get("asset_id")) for e in cls.exploded_index.get("assets") or []}

    def test_the_validation_document_matches_its_schema(self) -> None:
        self.assertTrue(self.schema, "schemas/mechanical_validation.schema.json is missing")
        errors = schema_validator.check(self.doc, self.schema)
        self.assertEqual(errors[:5], [], f"{len(errors)} schema error(s)")

    def test_every_exploded_assembly_was_validated(self) -> None:
        self.assertEqual(set(self.assemblies), self.exploded_ids)
        self.assertEqual(self.doc["counts"]["assemblies_validated"], len(self.exploded_ids))
        for asset_id, record in self.assemblies.items():
            self.assertEqual(record["asset_id"], asset_id)
            self.assertEqual(len(record["states"]), 4, asset_id)
            self.assertEqual(len(record["checks"]), len(CHECKS), asset_id)

    def test_the_state_counts_are_the_sum_of_the_assemblies(self) -> None:
        counts = self.doc["counts"]["states"]
        for state in STATES:
            actual = sum(1 for r in self.assemblies.values() if r["states"].get(state) is True)
            self.assertEqual(counts[state], actual, state)
        self.assertIn("states_are_not_interchangeable", self.doc)
        self.assertIn("promotion_rule", self.doc)

    def test_no_assembly_is_mechanically_verified_without_evidence(self) -> None:
        verified = sorted(a for a, r in self.assemblies.items() if r["states"]["MECHANICALLY_VERIFIED"])
        with_evidence = sorted(a for a, r in self.assemblies.items()
                               if (r.get("counts") or {}).get("parent_edges_with_evidence", 0) > 0)
        self.assertEqual(verified, with_evidence, "a verified state must rest on parent-edge evidence")
        self.assertEqual(self.doc["counts"]["states"]["MECHANICALLY_VERIFIED"], len(verified))

    def test_the_exploded_records_still_claim_no_mechanical_relationship(self) -> None:
        for entry in self.exploded_index.get("assets") or []:
            self.assertIs(entry.get("mechanical_relationship_claimed"), False)
            record = load(ROOT / str(entry.get("metadata_path") or "")) or {}
            layout = record.get("exploded_layout") or {}
            self.assertIs(layout.get("mechanical_relationship_claimed"), False, str(entry.get("asset_id")))
            self.assertEqual(layout.get("basis"), "computed_radial_from_assembly_centre")

    def test_a_visual_exploded_layout_needs_two_nodes(self) -> None:
        for asset_id, record in self.assemblies.items():
            if record["states"]["VISUALLY_EXPLODED"]:
                self.assertGreaterEqual((record.get("counts") or {}).get("components", 0), 2, asset_id)
        self.assertEqual(self.doc["counts"]["states"]["VISUALLY_EXPLODED"], len(self.exploded_ids),
                         "every exploded record is a visualisation with at least two nodes")

    def test_no_structural_error_was_recorded(self) -> None:
        self.assertEqual(self.doc["counts"]["findings_by_severity"]["error"], 0)
        for asset_id, record in self.assemblies.items():
            failing = [c["check"] for c in record["checks"] if c["status"] == "fail"]
            self.assertEqual(failing, [], f"{asset_id}: failed checks {failing}")
            self.assertTrue(record["states"]["STRUCTURALLY_VALID"], f"{asset_id}: structural state is false")
            self.assertIn(record["worst_severity"], (None, "warning"), asset_id)

    def test_the_node_references_are_checked_against_the_source_glb(self) -> None:
        identity = self.doc["counts"]["identity_confidence"]
        self.assertNotIn("unknown", identity, "no assembly fell back to an unchecked identity")
        self.assertNotIn("low", identity, "an assembly could not be checked against its GLB")
        for asset_id, record in self.assemblies.items():
            self.assertIn(record["identity_confidence"], {"high", "medium"}, asset_id)
            source = record.get("source") or {}
            self.assertTrue(source.get("glb_readable"), asset_id)
            self.assertGreater(int(source.get("node_count") or 0), 0, asset_id)
            statuses = {c["check"]: c["status"] for c in record["checks"]}
            self.assertIn(statuses["R2_source_glb"], {"pass", "warning"}, asset_id)
            self.assertIn(statuses["R10_identity"], {"pass", "warning"}, asset_id)

    def test_completeness_is_not_claimed_without_a_reference_part_list(self) -> None:
        for asset_id, record in self.assemblies.items():
            completeness = record.get("completeness") or {}
            self.assertEqual(completeness.get("status"), "not_verifiable", asset_id)
            self.assertIsNone(completeness.get("reference_part_list"), asset_id)

    def test_the_semantic_state_is_a_name_classification_with_its_record(self) -> None:
        self.assertGreater(self.doc["counts"]["states"]["SEMANTICALLY_CLASSIFIED"], 0)
        total_classified = sum((r.get("semantic") or {}).get("classified_components", 0)
                               for r in self.assemblies.values())
        self.assertEqual(sum((self.doc["counts"]["semantic_systems"] or {}).values()), total_classified)
        for asset_id, record in self.assemblies.items():
            semantic = record.get("semantic") or {}
            self.assertEqual(semantic.get("classified_components", 0) + semantic.get("unclassified_components", 0),
                             (record.get("counts") or {}).get("components"), asset_id)
            self.assertEqual(record["states"]["SEMANTICALLY_CLASSIFIED"],
                             semantic.get("classified_components", 0) > 0, asset_id)

    def test_the_record_requirements_match_the_exploded_schema(self) -> None:
        self.assertEqual(len(REQUIRED_RECORD_KEYS), 7)
        self.assertEqual(len(REQUIRED_COMPONENT_KEYS), 8)
        record = load(ROOT / str((self.exploded_index.get("assets") or [{}])[0].get("metadata_path") or "")) or {}
        for key in REQUIRED_RECORD_KEYS:
            self.assertIn(key, record)
        for component in record.get("components") or []:
            for key in REQUIRED_COMPONENT_KEYS:
                self.assertIn(key, component)

    def test_the_report_exists_and_states_the_four_states(self) -> None:
        path = ROOT / "reports" / "phase5_2" / "MECHANICAL_VALIDATION_REPORT.md"
        self.assertTrue(path.is_file(), "reports/phase5_2/MECHANICAL_VALIDATION_REPORT.md is missing")
        text = path.read_text(encoding="utf-8")
        for state in STATES:
            self.assertIn(state, text)


if __name__ == "__main__":
    unittest.main()
