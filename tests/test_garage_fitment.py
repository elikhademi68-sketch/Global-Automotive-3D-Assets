"""Phase 6.1 garage tests: real acquired assets, PBR materials, and the vehicle
fitment / attachment-point system.

Standard library only. Run with: python3 -m unittest discover -s tests
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GARAGE = ROOT / "data" / "garage"
ACQUIRED = GARAGE / "acquired"
FITMENT = GARAGE / "fitment"
ENVIRONMENTS = ROOT / "data" / "garage_environments"
APP = ROOT / "garage" / "index.html"
sys.path.insert(0, str(ROOT / "07_TOOLS_AND_CONVERSION" / "GLB_Optimization"))
from glb_parser import parse_glb  # noqa: E402


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


class GarageRealAssetsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.equipment_doc = load(ACQUIRED / "equipment.json") or {}
        cls.materials_doc = load(ACQUIRED / "materials.json") or {}
        cls.decisions = load(ACQUIRED / "decisions.json") or {}
        cls.asset_index = load(ROOT / "ASSET_INDEX.json") or {}

    def test_real_assets_are_kept_apart_from_the_generated_placeholders(self) -> None:
        for row in self.equipment_doc.get("equipment") or []:
            self.assertTrue(str(row["glb"]).startswith("data/garage_environments/acquired/"),
                            f"{row['asset_id']} is not stored under acquired/")
            self.assertFalse(str(row["glb"]).startswith(
                "data/garage_environments/garage_equipment/"),
                f"{row['asset_id']} is stored among the generated placeholders")
            self.assertTrue(row.get("preview_path"), f"{row['asset_id']} has no preview")
            self.assertTrue((ROOT / str(row["preview_path"])).is_file())
        # A generated placeholder must not be listed as an acquired real asset.
        placeholder_ids = {row["asset_id"] for row in
                           (load(GARAGE / "equipment.json") or {}).get("equipment") or []}
        for row in self.equipment_doc.get("equipment") or []:
            self.assertNotIn(row["asset_id"], placeholder_ids)

    def test_every_acquired_asset_carries_its_own_evidence(self) -> None:
        required = ["asset_id", "name", "source_url", "creator", "license", "triangle_count",
                    "sha256", "validation_status", "local_path", "metadata_path"]
        for row in self.equipment_doc.get("equipment") or []:
            meta = load(ROOT / str(row["metadata_path"]))
            self.assertIsInstance(meta, dict, f"{row['asset_id']} has no metadata.json")
            for field in required:
                self.assertTrue(str(meta.get(field) or "").strip() or meta.get(field) == 0,
                                f"{row['asset_id']} metadata has no {field}")
            self.assertEqual(meta["source_type"], "acquired")
            self.assertEqual(meta["validation_status"], "valid")
            self.assertIn(meta["license"], ("CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0"))
            self.assertTrue(str(meta["source_url"]).startswith("https://"))
            # The stored GLB has to exist and match its recorded hash and triangles.
            glb = ROOT / str(meta["local_path"])
            self.assertTrue(glb.is_file(), f"{meta['local_path']} is not stored")
            parsed = parse_glb(glb)
            self.assertTrue(parsed.valid, f"{row['asset_id']} GLB errors: {parsed.errors[:3]}")
            self.assertEqual(meta["sha256"], parsed.sha256)
            self.assertEqual(meta["triangle_count"], parsed.triangles)
            self.assertGreater(parsed.triangles, 0)

    def test_no_acquired_asset_repeats_a_hash(self) -> None:
        hashes = [row["sha256"] for row in self.equipment_doc.get("equipment") or []]
        self.assertEqual(len(hashes), len(set(hashes)), "two acquired assets share a SHA-256")
        index_hashes = {str(a.get("sha256")) for a in self.asset_index.get("assets") or []}
        for digest in hashes:
            self.assertNotIn(digest, index_hashes,
                             "an acquired garage asset duplicates a stored vehicle asset")

    def test_every_acquired_material_stores_real_image_maps(self) -> None:
        for row in self.materials_doc.get("materials") or []:
            meta = load(ROOT / str(row["metadata_path"]))
            self.assertIsInstance(meta, dict)
            self.assertEqual(meta["source_type"], "acquired")
            self.assertIn("Diffuse", meta.get("maps") or {})
            for name, entry in (meta.get("maps") or {}).items():
                path = ROOT / str(entry["path"])
                self.assertTrue(path.is_file(), f"{row['asset_id']}: {name} map is missing")
                data = path.read_bytes()
                self.assertTrue(data.startswith(b"\xff\xd8\xff") or data.startswith(b"\x89PNG"),
                                f"{row['asset_id']}: {name} is not a JPEG or PNG")
                self.assertLess(len(data), 2_500_000, f"{row['asset_id']}: {name} is over the cap")

    def test_every_candidate_has_a_recorded_decision(self) -> None:
        if not self.decisions:
            self.skipTest("no acquisition run has been recorded yet")
        counts = self.decisions.get("counts") or {}
        decisions = self.decisions.get("decisions") or []
        self.assertEqual(counts.get("accepted", 0) + counts.get("rejected", 0)
                         + counts.get("skipped", 0), len(decisions))
        for row in decisions:
            self.assertIn(row.get("decision"), ("accepted", "rejected", "skipped"))
            if row["decision"] == "rejected":
                self.assertTrue(str(row.get("reason") or "").strip(),
                                f"{row.get('candidate_id')} was rejected with no reason")
        if counts.get("accepted"):
            self.assertTrue(self.equipment_doc.get("equipment") or self.materials_doc.get("materials"),
                            "the run accepted a candidate but nothing is stored")

    def test_the_generated_geometry_carries_uvs_for_the_pbr_materials(self) -> None:
        glb = ENVIRONMENTS / "base_room" / "garage_room_shell_v1" / "garage_room_shell_v1.glb"
        self.assertTrue(glb.is_file())
        self.assertIn(b"TEXCOORD_0", glb.read_bytes(),
                      "the generated room shell carries no UV attribute for a PBR texture")


class GarageFitmentTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.index = load(FITMENT / "index.json") or {}
        cls.parts = load(FITMENT / "parts.json") or {}
        cls.vehicles = load(GARAGE / "vehicles" / "index.json") or {}

    def test_every_listed_vehicle_has_a_fitment_record(self) -> None:
        vehicles = self.index.get("vehicles") or []
        self.assertTrue(vehicles, "no vehicle has a fitment record")
        self.assertEqual(self.index.get("count"), len(vehicles))
        listed = {row["asset_id"] for row in self.vehicles.get("vehicles") or []}
        for row in vehicles:
            self.assertIn(row["asset_id"], listed)
            self.assertGreater(row["attachment_count"], 0,
                               f"{row['asset_id']} has no attachment point")

    def test_attachment_points_are_computed_and_inside_the_vehicle(self) -> None:
        for row in self.index.get("vehicles") or []:
            document = load(ROOT / str(row["detail_path"]))
            self.assertIsInstance(document, dict)
            coordinate = document.get("coordinate_system") or {}
            low = coordinate.get("vehicle_bounds_min_m") or [0, 0, 0]
            high = coordinate.get("vehicle_bounds_max_m") or [0, 0, 0]
            for point in document.get("attachment_points") or []:
                self.assertEqual(point["confidence"], "computed",
                                 f"{row['asset_id']}: {point['id']} claims another confidence")
                position = point["point_m"]
                for axis in range(3):
                    self.assertGreaterEqual(position[axis], low[axis] - 0.05,
                                            f"{row['asset_id']}: {point['id']} outside the bounds")
                    self.assertLessEqual(position[axis], high[axis] + 0.05,
                                         f"{row['asset_id']}: {point['id']} outside the bounds")
                envelope = point["envelope_m"]
                for key in ("x", "y", "z"):
                    self.assertGreater(envelope[key], 0.0)

    def test_no_confirmed_fitment_is_claimed_without_documented_evidence(self) -> None:
        self.assertFalse(self.index.get("confirmed_fitment_claimed"))
        documented = int(self.index.get("documented_compatibility_entries") or 0)
        for row in self.index.get("vehicles") or []:
            document = load(ROOT / str(row["detail_path"])) or {}
            for fit in document.get("fitment") or []:
                if fit.get("confirmed_fitment"):
                    self.assertGreater(documented, 0,
                                       f"{row['asset_id']}: confirmed fitment with no evidence")
                if fit.get("documented_compatibility") != "none_recorded":
                    self.assertGreater(documented, 0,
                                       f"{row['asset_id']}: documented compatibility with no entry")

    def test_fitment_verdicts_and_counts_are_consistent(self) -> None:
        allowed = {"geometric_match", "interference", "proportion_mismatch", "scale_unknown",
                   "not_evaluated", "no_attachment"}
        for row in self.index.get("vehicles") or []:
            document = load(ROOT / str(row["detail_path"])) or {}
            counts: dict[str, int] = {}
            for fit in document.get("fitment") or []:
                self.assertIn(fit["verdict"], allowed)
                counts[fit["verdict"]] = counts.get(fit["verdict"], 0) + 1
                if fit["verdict"] == "interference":
                    self.assertGreater(float(fit.get("interference_m") or 0.0), 0.0)
            self.assertEqual(counts, document.get("verdict_counts"),
                             f"{row['asset_id']}: verdict counts do not match the rows")

    def test_a_part_with_unknown_scale_is_not_given_a_metric_fit(self) -> None:
        parts = self.parts.get("parts") or []
        self.assertTrue(parts, "no customization part was measured")
        for part in parts:
            if part.get("scale_known"):
                self.assertTrue(part.get("size_m"), f"{part['asset_id']}: no size")
                for value in part["size_m"]:
                    self.assertGreater(float(value), 0.0)
            if part.get("quantized"):
                self.assertFalse(part.get("scale_known"),
                                 f"{part['asset_id']}: a quantized part claims metre-scale bounds")
        for row in self.index.get("vehicles") or []:
            document = load(ROOT / str(row["detail_path"])) or {}
            for fit in document.get("fitment") or []:
                if fit["verdict"] == "scale_unknown":
                    self.assertIsNone(fit.get("scale"),
                                      f"{row['asset_id']}: an unknown scale was given a number")

    def test_the_app_uses_the_fitment_and_the_real_assets(self) -> None:
        source = APP.read_text(encoding="utf-8")
        for marker in ("realToggle", "applyEnvironmentTextures", "toggleRealAssets",
                       "realAlternativesFor", "fitmentPlacement", "attachmentFor",
                       "data/garage/acquired/equipment.json", "data/garage/acquired/materials.json",
                       "data/garage/fitment/", "usedAttachments", "fitmentVerdicts"):
            self.assertIn(marker, source, f"the app does not use {marker}")
        # The Phase 6.0 room and configurations must still be there.
        for marker in ("room.room_id", "loadPlacements", "buildComponents",
                       "applyCustomization", "saveBuild", "renderRoomInfo"):
            self.assertIn(marker, source, f"the Phase 6.0 behaviour marker {marker} is gone")


if __name__ == "__main__":
    unittest.main()
