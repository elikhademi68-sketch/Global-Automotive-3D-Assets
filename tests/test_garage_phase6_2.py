"""Phase 6.2 tests: functional equipment specs, the evidence-based fitment fields
and the Phase 6.2 reports.

Standard library only. Run with: python3 -m unittest discover -s tests
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GARAGE = ROOT / "data" / "garage"
REPORTS = ROOT / "reports" / "phase6_2"
APP = ROOT / "garage" / "index.html"

EVIDENCE_FIELDS = ("make", "model", "generation", "model_year", "trim", "wheel_bolt_pattern",
                   "centre_bore_mm", "wheel_diameter_in", "wheel_width_in", "offset_et_mm",
                   "tyre_size", "suspension_compatibility", "brake_clearance_mm",
                   "oem_part_references")


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


class GaragePhase62Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.functions = load(GARAGE / "equipment_functions.json") or {}
        cls.specs = load(GARAGE / "fitment" / "specifications.json") or {}
        cls.evidence = load(GARAGE / "fitment" / "evidence" / "index.json") or {}
        cls.acquired = load(GARAGE / "acquired" / "equipment.json") or {}
        cls.placeholders = load(GARAGE / "equipment.json") or {}

    def test_every_equipment_item_declares_what_it_can_and_cannot_do(self) -> None:
        entries = self.functions.get("entries") or []
        self.assertTrue(entries, "no functional equipment spec was built")
        self.assertEqual(len(entries),
                         len(self.placeholders.get("equipment") or [])
                         + len(self.acquired.get("equipment") or []))
        for entry in entries:
            self.assertTrue(entry.get("function"), f"{entry.get('asset_id')}: no function")
            self.assertTrue(entry.get("not_simulated"),
                            f"{entry.get('asset_id')}: does not say what is not simulated")
            self.assertTrue(str(entry.get("operational_claim") or "").startswith("Declared behaviour"),
                            f"{entry.get('asset_id')}: a visible GLB must not be called operational")
            self.assertIn(entry.get("source_type"),
                          ("generated_placeholder", "acquired_real_asset"))

    def test_the_sixteen_professional_categories_are_listed(self) -> None:
        categories = self.functions.get("professional_categories") or []
        self.assertEqual(len(categories), 16)
        ids = {row["category_id"] for row in categories}
        for needed in ("two_post_lift", "four_post_lift", "scissor_lift", "motorcycle_lift",
                       "tyre_changer", "wheel_balancer", "obd_scanner", "oscilloscope",
                       "battery_charger", "engine_crane", "engine_stand", "dyno",
                       "wheel_alignment", "brake_service", "ac_service", "tool_cabinet"):
            self.assertIn(needed, ids, f"the professional category {needed} is not listed")
        for row in categories:
            self.assertIn(row.get("status"), ("real_asset_acquired", "placeholder_or_none"))
            if row["status"] == "real_asset_acquired":
                self.assertTrue(row.get("real_assets"))

    def test_the_obd_and_dyno_integration_points_are_declared(self) -> None:
        entries = self.functions.get("entries") or []
        obd = [row for row in entries if row.get("obd_interface")]
        dyno = [row for row in entries if row.get("vehicle_positioning")]
        self.assertTrue(obd, "no equipment carries the OBD interface point")
        for row in obd:
            interface = row["obd_interface"]
            self.assertTrue(interface.get("port"))
            self.assertIn("separate OBD-II", interface.get("connection") or "")
        self.assertTrue(dyno, "no equipment carries the dyno positioning specification")
        for row in dyno:
            self.assertTrue(row["vehicle_positioning"].get("anchor"))
            self.assertGreater(float(row["vehicle_positioning"].get("support_height_m") or 0), 0.0)

    def test_fitment_fields_are_documented_or_unknown_never_guessed(self) -> None:
        vehicles = self.specs.get("vehicles") or []
        self.assertTrue(vehicles, "no structured fitment specification was built")
        entries = self.evidence.get("entries") or []
        for row in vehicles:
            fields = row.get("fields") or {}
            for name in EVIDENCE_FIELDS:
                self.assertIn(name, fields, f"{row['asset_id']}: field {name} is missing")
                field = fields[name]
                if field["status"] == "documented":
                    for key in ("source_url", "source_type", "applicable_range",
                                "verification_status"):
                        self.assertTrue(str(field.get(key) or "").strip(),
                                        f"{row['asset_id']}: {name} claims documentation "
                                        f"without {key}")
                if field["status"] == "unknown":
                    self.assertIsNone(field.get("value"),
                                      f"{row['asset_id']}: {name} is unknown but has a value")
            self.assertEqual(row["documented_field_count"],
                             sum(1 for field in fields.values()
                                 if field["status"] == "documented"))
        if not entries:
            for row in vehicles:
                self.assertEqual(row["documented_field_count"], 0,
                                 f"{row['asset_id']}: a documented field exists with no evidence "
                                 "entry")
            self.assertFalse(self.specs.get("confirmed_fitment_claimed"))

    def test_acquired_equipment_records_carry_the_phase_6_2_fields(self) -> None:
        for row in self.acquired.get("equipment") or []:
            meta = load(ROOT / str(row["metadata_path"])) or {}
            self.assertTrue(meta.get("professional_category"),
                            f"{row['asset_id']}: no professional category")
            self.assertEqual(meta.get("download_status"), "downloaded")
            self.assertTrue(meta.get("conversion_history"),
                            f"{row['asset_id']}: no conversion history")
            quality = meta.get("asset_quality") or {}
            self.assertIn("has_uv", quality)
            self.assertIn("verdict", quality)
            self.assertTrue(str(meta.get("source_url") or "").startswith("https://"))
            self.assertTrue(str(meta.get("creator") or "").strip())
            self.assertTrue(str(meta.get("license") or "").strip())

    def test_the_phase_6_2_reports_exist_and_state_honest_limits(self) -> None:
        for name in ("EQUIPMENT_ACQUISITION_REPORT.md", "MISSING_EQUIPMENT.md", "LICENSE_AUDIT.md",
                     "ASSET_QUALITY_REPORT.md", "FITMENT_EVIDENCE_REPORT.md",
                     "GARAGE_VALIDATION_REPORT.md"):
            path = REPORTS / name
            self.assertTrue(path.is_file(), f"reports/phase6_2/{name} is missing")
            self.assertGreater(path.stat().st_size, 200, f"{name} is empty")
        missing = (REPORTS / "MISSING_EQUIPMENT.md").read_text(encoding="utf-8")
        self.assertIn("never reported as real", missing)
        evidence = (REPORTS / "FITMENT_EVIDENCE_REPORT.md").read_text(encoding="utf-8")
        self.assertIn("not a fitment confirmation", evidence)
        licence = (REPORTS / "LICENSE_AUDIT.md").read_text(encoding="utf-8")
        self.assertIn("inferred from the fact", licence,
                      "the licence audit must say a public page is not a licence")

    def test_phase_6_0_and_6_1_behaviour_is_still_in_the_app(self) -> None:
        source = APP.read_text(encoding="utf-8")
        for marker in ("toggleRealAssets", "loadPlacements", "buildComponents",
                       "attachmentFor", "fitmentPlacement", "saveBuild", "renderRoomInfo"):
            self.assertIn(marker, source, f"the app lost {marker}")


if __name__ == "__main__":
    unittest.main()
