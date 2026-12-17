"""OEM identification tests (Phase 5.2, Workstream D): no part number is invented,
a null field stays null and every identification carries its source and evidence."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
sys.path.insert(0, str(ROOT / "tests"))
import schema_validator  # noqa: E402

CONFIDENCE = ["CONFIRMED", "HIGH_CONFIDENCE", "POSSIBLE", "UNKNOWN"]
VERIFICATION = {"CONFIRMED": "verified", "HIGH_CONFIDENCE": "source_supported",
                "POSSIBLE": "unverified", "UNKNOWN": "unverified"}


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


class OemIdentificationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.doc = load(DATA / "oem" / "identifications.json") or {}
        cls.index_doc = load(DATA / "oem" / "index.json") or {}
        cls.schema = load(ROOT / "schemas" / "oem_identification.schema.json") or {}
        cls.asset_index = load(ROOT / "ASSET_INDEX.json") or {}
        cls.asset_ids = {str(a.get("asset_id")) for a in cls.asset_index.get("assets") or []}
        cls.records = cls.doc.get("assets") or {}
        cls.drop = load(ROOT / "07_TOOLS_AND_CONVERSION" / "Intelligence" / "oem_cross_reference.json") or {}
        cls.accepted = {str(e.get("asset_id")) for e in
                        ((load(DATA / "compatibility" / "oem_cross_reference.json") or {}).get("accepted_entries") or [])}

    def test_the_identification_document_matches_its_schema(self) -> None:
        self.assertTrue(self.schema, "schemas/oem_identification.schema.json is missing")
        errors = schema_validator.check(self.doc, self.schema)
        self.assertEqual(errors[:5], [], f"{len(errors)} schema error(s)")

    def test_every_stored_asset_has_an_identification_record(self) -> None:
        self.assertEqual(set(self.records), self.asset_ids)
        self.assertEqual(self.doc["counts"]["assets"], len(self.asset_ids))
        for asset_id, record in self.records.items():
            self.assertEqual(record["asset_id"], asset_id)
            self.assertIn(record["confidence"], CONFIDENCE, asset_id)
            self.assertTrue(str(record.get("evidence") or "").strip(), asset_id)
            self.assertTrue(str(record.get("source") or "").strip(), asset_id)

    def test_the_confidence_counts_are_the_sum_of_the_records(self) -> None:
        counts = self.doc["counts"]["by_confidence"]
        for level in CONFIDENCE:
            actual = sum(1 for r in self.records.values() if r["confidence"] == level)
            self.assertEqual(counts[level], actual, level)
        self.assertEqual(sum(counts.values()), len(self.records))
        self.assertEqual(self.asset_index["summary"]["total_assets"], len(self.records))

    def test_the_verification_status_follows_the_confidence(self) -> None:
        for asset_id, record in self.records.items():
            self.assertEqual(record["verification_status"], VERIFICATION[record["confidence"]], asset_id)

    def test_no_part_number_exists_without_an_accepted_entry(self) -> None:
        for asset_id, record in self.records.items():
            numbers = record.get("oem_part_numbers") or []
            if not numbers:
                continue
            self.assertIn(asset_id, self.accepted, f"{asset_id}: a part number without an accepted entry")
            self.assertIn(record["confidence"], {"CONFIRMED", "HIGH_CONFIDENCE"}, asset_id)
            self.assertTrue(record.get("vehicle_ids"), f"{asset_id}: a part number without a vehicle application")
            for item in numbers:
                self.assertTrue(str(item.get("part_number") or "").strip(), asset_id)
                self.assertIn(item.get("kind"), {"primary", "alternative", "superseded"}, asset_id)
                self.assertTrue(str(item.get("source") or "").strip(), asset_id)

    def test_the_part_number_count_is_the_number_of_assets_that_carry_one(self) -> None:
        with_number = sum(1 for r in self.records.values() if r.get("oem_part_numbers"))
        self.assertEqual(self.doc["counts"]["with_oem_part_number"], with_number)
        if not self.drop.get("entries"):
            self.assertEqual(with_number, 0, "the drop is empty, so no asset carries a part number")

    def test_an_unbranded_field_never_becomes_a_manufacturer(self) -> None:
        for asset_id, record in self.records.items():
            brand = (record["identifications"].get("brand") or {})
            recorded = str(brand.get("recorded_field") or "")
            if recorded.lower() == "unbranded":
                self.assertIsNone(brand.get("value"), asset_id)
                self.assertEqual(record["manufacturer_ids"], [], asset_id)
                self.assertEqual(record["confidence"], "UNKNOWN", asset_id)

    def test_unknown_fields_stay_null_or_empty(self) -> None:
        for asset_id, record in self.records.items():
            if record["confidence"] != "UNKNOWN":
                continue
            ids = record["identifications"]
            self.assertEqual(record["oem_part_numbers"], [], asset_id)
            self.assertEqual(record["vehicle_ids"], [], asset_id)
            self.assertIsNone(ids["oem_part_number"]["value"], asset_id)
            self.assertIsNone(ids["model_year"]["value"], asset_id)
            self.assertIsNone(ids["engine_variant"]["value"], asset_id)
            self.assertIsNone(ids["transmission_variant"]["value"], asset_id)
            self.assertEqual(ids["interchange_references"]["value"], [], asset_id)
            self.assertIsNone(ids["supplier_reference"]["value"], asset_id)
            self.assertEqual(ids["applicable_vehicles"]["vehicle_ids"], [], asset_id)
            self.assertIsNone(ids["applicable_vehicles"]["fitment_statement"], asset_id)

    def test_every_identification_field_the_brief_names_is_present(self) -> None:
        for field in ("oem_part_number", "manufacturer_id", "brand", "vehicle_model", "model_year",
                      "engine_variant", "component_category", "interchange_references", "supplier_reference",
                      "applicable_vehicles", "transmission_variant"):
            self.assertIn(field, self.doc.get("identification_fields") or [], field)
        for asset_id, record in self.records.items():
            for field in self.doc["identification_fields"]:
                self.assertIn(field, record["identifications"], f"{asset_id}: {field}")

    def test_the_compact_index_agrees_with_the_full_document(self) -> None:
        compact = self.index_doc.get("assets") or {}
        self.assertEqual(set(compact), set(self.records))
        for asset_id, record in compact.items():
            full = self.records[asset_id]
            self.assertEqual(record["confidence"], full["confidence"], asset_id)
            self.assertEqual(record["verification_status"], full["verification_status"], asset_id)
            self.assertEqual(record["oem_part_numbers"], [p["part_number"] for p in full["oem_part_numbers"]], asset_id)
            self.assertEqual(record["manufacturer_ids"], full["manufacturer_ids"], asset_id)
            self.assertEqual(record["evidence"], full["evidence"], asset_id)
        self.assertEqual(self.index_doc["counts"], self.doc["counts"])

    def test_the_rules_are_recorded_and_the_report_exists(self) -> None:
        self.assertGreaterEqual(len(self.doc.get("rules") or []), 5)
        path = ROOT / "reports" / "phase5_2" / "OEM_IDENTIFICATION_REPORT.md"
        self.assertTrue(path.is_file(), "reports/phase5_2/OEM_IDENTIFICATION_REPORT.md is missing")
        text = path.read_text(encoding="utf-8")
        for level in CONFIDENCE:
            self.assertIn(level, text)


if __name__ == "__main__":
    unittest.main()
