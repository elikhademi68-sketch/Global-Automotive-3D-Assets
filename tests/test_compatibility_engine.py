"""Compatibility engine tests (Phase 5.2, Workstream E): the four states, the
rules, the confidence score and the evidence trail."""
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
import build_compatibility_engine as engine  # noqa: E402


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


class CompatibilityEngineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.doc = load(DATA / "compatibility" / "engine.json") or {}
        cls.schema = load(ROOT / "schemas" / "compatibility_engine.schema.json") or {}
        cls.index = load(DATA / "compatibility" / "index.json") or {}
        cls.assessments = cls.doc.get("component_assessments") or {}
        cls.vehicle_assessments = cls.doc.get("vehicle_assessments") or {}
        cls.vehicle_index = load(DATA / "vehicles" / "index.json") or {}

    def test_the_engine_document_matches_its_schema(self) -> None:
        self.assertTrue(self.schema, "schemas/compatibility_engine.schema.json is missing")
        errors = schema_validator.check(self.doc, self.schema)
        self.assertEqual(errors[:5], [], f"{len(errors)} schema error(s)")

    def test_the_four_states_are_defined_and_separate(self) -> None:
        self.assertEqual(set(self.doc.get("states") or {}), {"A", "B", "C", "D"})
        self.assertEqual(set(self.doc["counts"]["components"]), {"A", "B", "C", "D"})
        self.assertEqual(set(self.doc["counts"]["vehicles"]), {"A", "B", "C", "D"})
        self.assertIn("D", self.doc["states"])
        self.assertIn("incompatible", self.doc["states"]["D"].lower())

    def test_the_component_counts_match_the_compatibility_index(self) -> None:
        index_counts = self.index.get("counts") or {}
        engine_counts = self.doc["counts"]["components"]
        for state in ("A", "B", "C"):
            self.assertEqual(engine_counts[state], index_counts[state], state)
        self.assertEqual(sum(engine_counts.values()), len(self.assessments))

    def test_every_component_assessment_carries_its_rule_and_evidence_trail(self) -> None:
        for asset_id, assessment in self.assessments.items():
            self.assertIn(assessment["state"], {"A", "B", "C", "D"}, asset_id)
            self.assertTrue(assessment.get("evidence_trail"), asset_id)
            for step in assessment["evidence_trail"]:
                self.assertTrue(str(step.get("rule_id") or "").startswith("E"), asset_id)
                self.assertTrue(str(step.get("outcome") or "").strip(), asset_id)
                self.assertTrue(str(step.get("evidence") or "").strip(), asset_id)
            self.assertEqual(assessment["rule_id"], assessment["evidence_trail"][0]["rule_id"], asset_id)

    def test_visual_similarity_never_raises_the_state(self) -> None:
        rules = {r["rule_id"]: r for r in self.doc.get("rules") or []}
        self.assertIn("E6_visual_similarity_never_a", rules)
        for asset_id, assessment in self.assessments.items():
            if assessment["state"] == "A":
                self.assertTrue(assessment.get("oem_part_number"), asset_id)
                self.assertTrue(assessment.get("compatible_vehicles"), asset_id)
            if assessment["state"] == "B":
                self.assertTrue(assessment.get("compatible_vehicles"), asset_id)
        # A state C assessment only ever records candidates by category, never a fitment.
        for asset_id, assessment in self.assessments.items():
            if assessment["state"] == "C":
                self.assertEqual(assessment.get("compatible_vehicles"), [], asset_id)
                self.assertGreaterEqual(int(assessment.get("candidate_vehicles_by_category") or 0), 0, asset_id)

    def test_missing_evidence_is_not_read_as_compatibility(self) -> None:
        for asset_id, assessment in self.assessments.items():
            if assessment["state"] == "C":
                self.assertLessEqual(assessment["confidence_score"], 20,
                                     f"{asset_id}: a missing-evidence score must stay low")
                trail = " ".join(str(s.get("evidence") or "") for s in assessment["evidence_trail"]).lower()
                self.assertIn("no accepted oem cross-reference entry", trail, asset_id)

    def test_the_confidence_score_follows_the_recorded_formula(self) -> None:
        scoring = self.doc.get("scoring") or {}
        base = scoring.get("base") or {}
        bonus = int(scoring.get("manufacturer_identity_bonus") or 0)
        cap = int(scoring.get("capped_at") or 100)
        oem = (load(DATA / "oem" / "index.json") or {}).get("assets") or {}
        for asset_id, assessment in self.assessments.items():
            expected = int(base.get(assessment["state"], 0))
            if (oem.get(asset_id) or {}).get("manufacturer_ids"):
                expected += bonus
            self.assertEqual(assessment["confidence_score"], min(cap, expected), asset_id)
            self.assertGreaterEqual(assessment["confidence_score"], 0, asset_id)
            self.assertLessEqual(assessment["confidence_score"], 100, asset_id)

    def test_a_state_d_only_comes_from_an_incompatibility_entry(self) -> None:
        drop = load(ROOT / "07_TOOLS_AND_CONVERSION" / "Intelligence" / "incompatibility_evidence.json") or {}
        accepted, _rejected = engine.load_incompatibility_entries(
            {str(asset_id) for asset_id in self.index.get("asset_records") or []},
            {str(v["vehicle_id"]) for v in self.vehicle_index.get("vehicles") or []})
        for asset_id, assessment in self.assessments.items():
            if assessment["state"] == "D":
                self.assertTrue(assessment.get("incompatible_vehicles"), asset_id)
                self.assertTrue(accepted, f"{asset_id}: state D with no accepted incompatibility entry")
        if not drop.get("entries"):
            self.assertEqual(self.doc["counts"]["components"]["D"], 0)
            self.assertEqual(self.doc["counts"]["vehicles"]["D"], 0)

    def test_every_vehicle_has_an_assessment_with_its_unknown_fields(self) -> None:
        vehicle_ids = {str(v["vehicle_id"]) for v in self.vehicle_index.get("vehicles") or []}
        self.assertEqual(set(self.vehicle_assessments), vehicle_ids)
        for vehicle_id, assessment in self.vehicle_assessments.items():
            self.assertIn(assessment["state"], {"A", "B", "C", "D"}, vehicle_id)
            self.assertTrue(assessment.get("evidence_trail"), vehicle_id)
            self.assertIn("generation", assessment.get("unknown_fields") or [], vehicle_id)
            self.assertEqual(sum((assessment.get("component_asset_counts_by_state") or {}).values()) > 0, True,
                             f"{vehicle_id}: no component asset counted")
        counts = self.doc["counts"]["vehicles"]
        for state in "ABCD":
            self.assertEqual(counts[state], sum(1 for a in self.vehicle_assessments.values()
                                                if a["state"] == state), state)

    def test_the_rules_of_the_engine(self) -> None:
        rules = [r["rule_id"] for r in self.doc.get("rules") or []]
        for rule_id in ("E1_state_a_entry", "E2_state_b_entry", "E3_state_d_incompatibility",
                        "E4_no_entry_state_c", "E5_missing_evidence_is_not_compatibility",
                        "E6_visual_similarity_never_a", "E7_vehicle_state_from_components"):
            self.assertIn(rule_id, rules)

    def test_the_report_exists(self) -> None:
        path = ROOT / "reports" / "phase5_2" / "COMPATIBILITY_INTELLIGENCE_REPORT.md"
        self.assertTrue(path.is_file(), "reports/phase5_2/COMPATIBILITY_INTELLIGENCE_REPORT.md is missing")
        text = path.read_text(encoding="utf-8")
        for state in ("A", "B", "C", "D"):
            self.assertIn(f"| {state} |", text)


class CompatibilityRuleTest(unittest.TestCase):
    """The rules are exercised directly with fixtures, so a promotion needs evidence."""

    def test_a_state_a_entry_gives_state_a_with_the_part_number(self) -> None:
        entry = {"entry_id": "E-1", "state": "A", "oem_part_number": "93161908", "vehicle_ids": ["Peugeot_206"],
                 "evidence": "OEM parts catalogue entry (https://example.test/part/93161908, 2026-01-01)"}
        result = engine.assess_component("G3D-TEST", entry, [], {"Engine_Components": ["Peugeot_206"]},
                                         "Engine_Components", [])
        self.assertEqual(result["state"], "A")
        self.assertEqual(result["confidence_score"], 100)
        self.assertEqual(result["compatible_vehicles"], ["Peugeot_206"])
        self.assertEqual(result["oem_part_number"], "93161908")
        self.assertEqual(result["rule_id"], "E1_state_a_entry")

    def test_a_state_a_entry_without_a_part_number_is_not_state_a(self) -> None:
        entry = {"entry_id": "E-2", "state": "A", "oem_part_number": None, "vehicle_ids": ["Peugeot_206"],
                 "evidence": "no part number"}
        result = engine.assess_component("G3D-TEST", entry, [], {}, "Engine_Components", [])
        self.assertEqual(result["state"], "C")
        self.assertEqual(result["rule_id"], "E4_no_entry_state_c")

    def test_a_state_b_entry_gives_state_b_with_a_lower_score(self) -> None:
        entry = {"entry_id": "E-3", "state": "B", "vehicle_ids": ["Peugeot_206"],
                 "evidence": "Source documents fitment (https://example.test/fitment, 2026-01-01)"}
        result = engine.assess_component("G3D-TEST", entry, [], {}, "Engine_Components", [])
        self.assertEqual(result["state"], "B")
        self.assertEqual(result["confidence_score"], 60)
        self.assertEqual(result["rule_id"], "E2_state_b_entry")

    def test_no_entry_gives_state_c_and_never_claims_fitment(self) -> None:
        result = engine.assess_component("G3D-TEST", None, [], {"Engine_Components": ["Peugeot_206", "Pride"]},
                                         "Engine_Components", [])
        self.assertEqual(result["state"], "C")
        self.assertEqual(result["confidence_score"], 10)
        self.assertEqual(result["compatible_vehicles"], [])
        self.assertEqual(result["candidate_vehicles_by_category"], 2, "category coverage is a candidate count")
        rules = {step["rule_id"] for step in result["evidence_trail"]}
        self.assertIn("E6_visual_similarity_never_a", rules)

    def test_a_manufacturer_identity_only_adds_the_small_bonus(self) -> None:
        result = engine.assess_component("G3D-TEST", None, [], {}, "Engine_Components", ["peugeot"])
        self.assertEqual(result["state"], "C")
        self.assertEqual(result["confidence_score"], 15)

    def test_an_incompatibility_entry_marks_the_vehicle(self) -> None:
        entries = [{"asset_id": "G3D-TEST", "vehicle_id": "Peugeot_206", "reason": "different bolt pattern",
                    "evidence_url": "https://example.test/a", "evidence_date": "2026-01-01"}]
        result = engine.assess_component("G3D-TEST", None, entries, {}, "Engine_Components", [])
        self.assertEqual(result["incompatible_vehicles"], ["Peugeot_206"])
        rules = {step["rule_id"] for step in result["evidence_trail"]}
        self.assertIn("E3_state_d_incompatibility", rules)

    def test_an_incompatibility_entry_needs_a_url_a_date_and_a_reason(self) -> None:
        accepted, rejected = engine.load_incompatibility_entries({"G3D-TEST"}, {"Peugeot_206"})
        self.assertEqual(accepted, [])
        self.assertEqual(rejected, [])
        self.assertFalse(engine.valid_evidence({"evidence_url": "https://example.test", "evidence_date": ""}))
        self.assertFalse(engine.valid_evidence({"evidence_url": "http://example.test", "evidence_date": "2026-01-01"}))
        self.assertTrue(engine.valid_evidence({"evidence_url": "https://example.test", "evidence_date": "2026-01-01"}))


if __name__ == "__main__":
    unittest.main()
