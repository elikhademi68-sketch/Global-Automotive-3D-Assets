"""Automated validation tests for Milestone 2 real vehicle GLB acquisition.

Runs offline against the committed manifest, the committed GLB files and the
viewer/garage index. It never downloads a file and never mutates the repository
except for the validator's own validation report when invoked directly.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REAL = ROOT / "REAL_VEHICLE_ASSETS"
MANIFESTS = REAL / "MANIFESTS"
REPORTS = REAL / "REPORTS"
VALIDATOR = ROOT / "07_TOOLS_AND_CONVERSION" / "Real_Vehicles" / "validate_real_acquisition.py"
ALLOWED_LICENSES = {"CC-BY-4.0", "CC-BY-SA-4.0", "CC0-1.0", "CC-BY-NC-4.0", "CC-BY-NC-SA-4.0"}
RELEASE_PREFIX = "https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/download/"

sys.path.insert(0, str(ROOT / "07_TOOLS_AND_CONVERSION" / "Real_Vehicles"))
import acquire_real_vehicles as acq  # noqa: E402


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class RealVehicleAcquisitionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = load(MANIFESTS / "real_vehicle_manifest.json")
        cls.index = load(MANIFESTS / "real_vehicle_index.json")
        cls.vehicles = cls.manifest["vehicles"]
        cls.counts = cls.manifest["counts"]

    def test_validator_passes_and_writes_report(self) -> None:
        result = subprocess.run([sys.executable, str(VALIDATOR)], cwd=ROOT,
                                capture_output=True, text=True, timeout=180, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + "\n" + result.stderr)
        self.assertIn("PASSED", result.stdout)
        report = load(REPORTS / "validation_report.json")
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["errors"], [])
        self.assertGreater(report["checks_passed"], 200)

    def test_real_files_were_really_acquired(self) -> None:
        self.assertGreater(len(self.vehicles), 0)
        self.assertGreaterEqual(self.counts["valid_glb_files"], 1)
        self.assertGreater(self.counts["total_bytes_acquired"], 0)
        self.assertGreaterEqual(self.counts["complete_vehicles"], 1)
        self.assertEqual(self.counts["complete_vehicles"],
                         sum(1 for r in self.vehicles if r["classification"] == "A_complete"))
        self.assertEqual(self.counts["x_ray_ready"], 0)
        self.assertFalse(self.manifest["phase_complete"])
        self.assertFalse(self.manifest.get("milestone_2_complete", False) and self.manifest.get("ci_status") != "passed")

    def test_complete_and_partial_are_separated(self) -> None:
        for r in self.vehicles:
            self.assertIn(r["classification"], {"A_complete", "B_partial"})
            self.assertIs(r["x_ray_ready"], False)
            self.assertIs(r["model_verified"], True)
            self.assertIs(r["real_production_vehicle"], True)
            self.assertTrue(str(r["authenticity_evidence"]).strip())
            self.assertEqual(r["validation_status"], "valid")
            if r["classification"] == "A_complete":
                self.assertGreaterEqual(r["triangle_count"], 1000)
                self.assertTrue(r["bounding_box"]["plausible_car_size"])
                self.assertGreater(r["mesh_count"], 0)
                self.assertNotIn("PARTIAL_VEHICLE_MODELS", r["expected_local_path"])
            else:
                self.assertTrue(r["partial_reasons"])
                if r["storage"] == "repository":
                    self.assertTrue(r["local_path"].startswith("REAL_VEHICLE_ASSETS/PARTIAL_VEHICLE_MODELS/"))

    def test_licences_are_permitted_and_unknown_never_assumed(self) -> None:
        for r in self.vehicles:
            self.assertIn(r["licence"], ALLOWED_LICENSES)
            self.assertIs(r["redistribution_allowed"], True)
            if r["licence"].startswith("CC-BY-NC"):
                self.assertIs(r["commercial_use_allowed"], False)
            else:
                self.assertIs(r["commercial_use_allowed"], True)
            self.assertTrue(str(r["licence_evidence"]).strip())
            self.assertTrue(str(r["source_url"]).startswith("https://"))
        for r in self.manifest.get("rejected", []):
            if r.get("license_id") is None:
                self.assertIsNone(r.get("commercial_use_allowed"))
                self.assertNotEqual(r.get("commercial_use_allowed"), True)
        self.assertGreater(self.manifest["counts"]["sources_checked"], 0)

    def test_duplicates_are_detected_and_not_counted(self) -> None:
        self.assertIn("duplicates_detected", self.counts)
        self.assertIn("candidates_misleading_generic", self.counts)
        seen = set()
        for r in self.vehicles:
            self.assertNotIn(r["sha256"], seen)
            seen.add(r["sha256"])
        self.assertEqual(self.counts["duplicates_detected"], self.counts["duplicate_files"])
        self.assertEqual(self.counts["duplicate_files"], len(self.manifest.get("duplicates", [])))

    def test_files_exist_and_sha_matches_for_inline_glbs(self) -> None:
        for r in self.vehicles:
            self.assertTrue(r["asset_url"].startswith(RELEASE_PREFIX), r["vehicle_id"])
            self.assertTrue(str(r["release_asset_name"]).endswith(".glb"), r["vehicle_id"])
            if r["storage"] == "repository":
                path = ROOT / r["local_path"]
                self.assertTrue(path.is_file(), r["local_path"])
                self.assertEqual(acq.sha256_file(path), r["sha256"], r["local_path"])
                self.assertEqual(path.stat().st_size, r["size_bytes"], r["local_path"])
            else:
                self.assertIsNone(r["local_path"], r["vehicle_id"])
            self.assertTrue((ROOT / r["metadata_path"]).is_file(), r["metadata_path"])
            self.assertTrue((ROOT / r["garage_detail_path"]).is_file(), r["garage_detail_path"])
            if r.get("thumbnail_path"):
                self.assertTrue((ROOT / r["thumbnail_path"]).is_file(), r["thumbnail_path"])

    def test_standard_names_and_layout(self) -> None:
        for r in self.vehicles:
            self.assertRegex(r["filename"], r"^[A-Z0-9]+_[A-Z0-9_]+\.glb$")
            self.assertNotIn("placeholder", r["filename"].lower())
            self.assertTrue(r["expected_local_path"].startswith("REAL_VEHICLE_ASSETS/"))
            self.assertTrue(r["expected_local_path"].endswith("/" + r["filename"]))
            if r["storage"] == "repository":
                self.assertEqual(r["local_path"], r["expected_local_path"])

    def test_viewer_and_garage_index_is_usable(self) -> None:
        self.assertEqual(len(self.index["vehicles"]), len(self.vehicles))
        by_id = {v["vehicle_id"]: v for v in self.vehicles}
        for entry in self.index["vehicles"]:
            self.assertIn(entry["vehicle_id"], by_id)
            self.assertEqual(entry["asset_id"], by_id[entry["vehicle_id"]]["asset_id"])
            self.assertTrue(entry["glb"]["asset_url"].startswith(RELEASE_PREFIX))
            self.assertIs(entry["glb"]["x_ray_ready"], False)
            self.assertEqual(entry["detail_path"], by_id[entry["vehicle_id"]]["garage_detail_path"])
            self.assertTrue((ROOT / entry["detail_path"]).is_file())

    def test_rerun_reuses_existing_records(self) -> None:
        inline = next((r for r in self.vehicles if r["storage"] == "repository"), None)
        self.assertIsNotNone(inline)
        if inline:
            self.assertTrue(acq.existing_record_usable(inline))
        release = next((r for r in self.vehicles if r["storage"] == "github_release"), None)
        if release:
            self.assertTrue(acq.existing_record_usable(release))

    def test_shortlist_does_not_claim_generic_source_as_real(self) -> None:
        self.assertIsNone(self.manifest.get("generic_sources_counted_as_real"))
        for r in self.vehicles:
            self.assertNotIn("kayquer", str(r.get("source_id", "")).lower())
            self.assertTrue(str(r.get("source_url", "")).startswith("https://sketchfab.com/"))

    def test_download_sources_and_report_are_documented(self) -> None:
        text = (REPORTS / "downloaded_sources.md").read_text(encoding="utf-8")
        self.assertIn("Upstream download URL", text)
        for r in self.vehicles:
            self.assertIn(r["filename"], text)
        report = (REPORTS / "MILESTONE_2_REPORT.md").read_text(encoding="utf-8")
        for marker in ("Sources checked", "GLB files actually downloaded", "Complete vehicle models",
                       "Partial vehicle models", "Rejected files", "Duplicate files",
                       "Coverage by brand", "Viewer and Garage connection", "CI status"):
            self.assertIn(marker, report)
        self.assertTrue((MANIFESTS / "acquisition_sources.json").is_file())
        for rel in ("licence_report.json", "coverage_report.json", "quality_report.json",
                    "incomplete_models_report.json"):
            self.assertTrue((REPORTS / rel).is_file(), rel)
        licence_report = load(REPORTS / "licence_report.json")
        self.assertEqual(len(licence_report["records"]), len(self.vehicles))
        coverage = load(REPORTS / "coverage_report.json")
        self.assertEqual(sum(coverage["by_brand"].values()), len(self.vehicles))
        incomplete = load(REPORTS / "incomplete_models_report.json")
        self.assertEqual(incomplete["count"], self.counts["partial_vehicles"])


if __name__ == "__main__":
    unittest.main()
