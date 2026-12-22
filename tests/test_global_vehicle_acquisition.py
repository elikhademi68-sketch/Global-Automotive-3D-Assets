"""Automated validation tests for the Global Vehicle GLB expansion milestone.

Runs offline against the committed global manifest/index, catalog, missing
report and required reports. It never downloads an asset.
"""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GLOBAL = ROOT / "GLOBAL_VEHICLE_ASSETS"
MANIFESTS = GLOBAL / "MANIFESTS"
REPORTS = GLOBAL / "REPORTS"
BASE = ROOT / "REAL_VEHICLE_ASSETS"
VALIDATOR = ROOT / "07_TOOLS_AND_CONVERSION" / "Real_Vehicles" / "validate_global_registry.py"
RELEASE_PREFIX = "https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/download/"
GLOBAL_TAG = "global-vehicle-glb-v1"
GLOBAL_TAG_V2 = "global-vehicle-glb-v2"
ALLOWED = {"CC-BY-4.0", "CC-BY-SA-4.0", "CC0-1.0", "CC-BY-NC-4.0", "CC-BY-NC-SA-4.0", "MIT", "Apache-2.0", "MPL-2.0", "UNKNOWN"}
CLASSIFICATIONS = {
    "COMPLETE_REAL_VEHICLE", "PARTIAL_REAL_VEHICLE", "LOW_POLY_REAL_VEHICLE",
    "GAME_READY_VEHICLE", "GENERIC_VEHICLE", "CONCEPT_VEHICLE", "UNVERIFIED_VEHICLE",
}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class GlobalVehicleAcquisitionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = load(MANIFESTS / "global_vehicle_manifest.json")
        cls.index = load(MANIFESTS / "global_vehicle_index.json")
        cls.catalog = load(MANIFESTS / "global_vehicle_catalog.json")
        cls.missing = load(MANIFESTS / "global_vehicle_missing.json")
        cls.sources = load(MANIFESTS / "global_asset_sources.json")
        cls.records = cls.manifest["vehicles"]
        cls.counts = cls.manifest["counts"]
        cls.baseline = load(BASE / "MANIFESTS" / "real_vehicle_manifest.json")

    def test_validator_passes_without_downloading(self) -> None:
        result = subprocess.run([sys.executable, str(VALIDATOR)], cwd=ROOT,
                                capture_output=True, text=True, timeout=180, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + "\n" + result.stderr)
        self.assertIn("PASSED", result.stdout)
        report = load(REPORTS / "global_validation_report.json")
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["errors"], [])
        self.assertGreater(report["checks_passed"], 200)

    def test_existing_175_are_preserved_unchanged(self) -> None:
        self.assertEqual(self.counts["preserved_existing_records"], 175)
        by_id = {r["vehicle_id"]: r for r in self.records}
        old_records = self.baseline["vehicles"]
        self.assertEqual(len(old_records), 175)
        for old in old_records:
            new = by_id.get(old["vehicle_id"])
            self.assertIsNotNone(new, old["vehicle_id"])
            for key in ("sha256", "size_bytes", "licence", "asset_url", "source_id"):
                self.assertEqual(new.get(key), old.get(key), f"{old['vehicle_id']}:{key}")

    def test_collection_actually_expanded(self) -> None:
        self.assertGreater(self.counts["total_records"], 175)
        self.assertGreater(self.counts["total_real_vehicle_models"], 175)
        self.assertGreaterEqual(self.counts["total_real_vehicle_models"], 230)
        self.assertGreaterEqual(self.counts["generic_vehicle_models"], 1)
        self.assertGreaterEqual(self.counts["concept_vehicle_models"], 1)
        self.assertGreater(self.counts["verified_glb_bytes"], 0)
        self.assertGreaterEqual(self.counts["unique_manufacturers"], 30)

    def test_real_generic_and_concept_are_separated(self) -> None:
        for r in self.records:
            self.assertIn(r["global_classification"], CLASSIFICATIONS)
            self.assertIs(r["x_ray_ready"], False)
            if r["real_production_vehicle"] is True:
                self.assertIn(r["global_classification"], {"COMPLETE_REAL_VEHICLE", "PARTIAL_REAL_VEHICLE"})
            else:
                self.assertIn(r["global_classification"], {"GENERIC_VEHICLE", "CONCEPT_VEHICLE"})
            if r.get("asset_origin") == "global_expansion":
                self.assertEqual(r["global_classification"], r["classification"])
            self.assertIn(r["global_classification"], r["classifications"])
        generic_brands = {r["brand"] for r in self.records if r["global_classification"] == "GENERIC_VEHICLE"}
        self.assertIn("Generic", generic_brands)
        concept_brands = {r["brand"] for r in self.records if r["global_classification"] == "CONCEPT_VEHICLE"}
        self.assertIn("Fictional", concept_brands)

    def test_licences_and_availability_groups_are_recorded(self) -> None:
        for r in self.records:
            self.assertIn(r["licence"], ALLOWED)
            self.assertIn(r["license_group"], {"COMMERCIAL_ALLOWED", "NON_COMMERCIAL_ONLY", "UNKNOWN_OR_UNVERIFIED"})
            self.assertTrue(str(r["licence_evidence"]).strip())
            self.assertTrue(str(r["source_url"]).startswith("https://"))
            groups = r["availability_groups"]
            if r["licence"] == "UNKNOWN":
                self.assertIsNone(r["commercial_use_allowed"])
                self.assertIsNone(r["redistribution_allowed"])
                self.assertEqual(r["license_group"], "UNKNOWN_OR_UNVERIFIED")
                self.assertIn("unknown_or_unverified", groups)
                continue
            self.assertIs(r["redistribution_allowed"], True)
            if r["commercial_use_allowed"] is True:
                self.assertEqual(r["license_group"], "COMMERCIAL_ALLOWED")
                self.assertIn("commercial_use_permitted", groups)
            else:
                self.assertEqual(r["license_group"], "NON_COMMERCIAL_ONLY")
                self.assertIn("non_commercial_only", groups)
            if "SA" in r["licence"]:
                self.assertIn("share_alike_required", groups)
            if r["attribution_required"] is True:
                self.assertIn("attribution_required", groups)
        self.assertGreater(self.counts["commercially_usable_assets"], 0)
        self.assertGreater(self.counts["non_commercial_assets"], 0)
        self.assertEqual(sum(self.manifest["by_license"].values()), len(self.records))
        self.assertEqual(sum(self.manifest["by_license_group"].values()), len(self.records))

    def test_new_assets_have_release_urls_and_verified_manifest(self) -> None:
        v1_records = [r for r in self.records if r.get("release_tag") == GLOBAL_TAG]
        v2_records = [r for r in self.records if r.get("release_tag") == GLOBAL_TAG_V2]
        self.assertGreater(len(v1_records), 0)
        self.assertGreater(len(v2_records), 0)
        release_v1 = load(REPORTS / "global_release_asset_manifest_v1.json")
        release_v2 = load(REPORTS / "global_release_asset_manifest_v2.json")
        v1_names = {a["asset_name"] for a in release_v1["assets"]}
        v2_names = {a["asset_name"] for a in release_v2["assets"]}
        self.assertEqual(v1_names, {r["release_asset_name"] for r in v1_records})
        self.assertEqual(v2_names, {r["release_asset_name"] for r in v2_records})
        for r in self.records:
            tag = r["release_tag"]
            self.assertTrue(r["asset_url"].startswith(RELEASE_PREFIX + tag + "/"), r["vehicle_id"])
            self.assertTrue(str(r.get("release_asset_name") or r.get("filename")).endswith(".glb"), r["vehicle_id"])
            if tag in (GLOBAL_TAG, GLOBAL_TAG_V2):
                self.assertEqual(r["storage"], "github_release")
        for r in v2_records:
            self.assertIn(r["release_asset_name"], v2_names)
        self.assertEqual(len(release_v2["assets"]), len(v2_records))
        self.assertEqual(self.counts["broken_asset_urls"], 0)

    def test_duplicates_are_detected_and_not_counted(self) -> None:
        shas = [r["sha256"] for r in self.records]
        self.assertEqual(len(shas), len(set(shas)))
        self.assertEqual(len(self.manifest.get("duplicates", [])), self.counts.get("duplicate_files", len(self.manifest.get("duplicates", []))))
        for d in self.manifest.get("rejected", []):
            self.assertEqual(d.get("validation_status"), "rejected")
            self.assertTrue(str(d.get("reason", "")).strip())

    def test_catalog_and_missing_report_are_honest(self) -> None:
        self.assertGreater(len(self.catalog["vehicles"]), len(self.records))
        self.assertEqual(len(self.catalog["vehicles"]), self.counts["catalog_vehicles"])
        self.assertEqual(len(self.missing["vehicles"]), self.counts["missing_vehicles"])
        self.assertGreater(len(self.missing["vehicles"]), 0)
        # A real acquired make/model must not be listed as missing.
        import re as _re
        norm = lambda s: _re.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).strip()
        acquired = {(norm(r["brand"]), norm(r["model"])) for r in self.records if r["real_production_vehicle"] is True}
        missing = {(norm(v["brand"]), norm(v["model"])) for v in self.missing["vehicles"]}
        self.assertTrue(acquired.isdisjoint(missing))

    def test_viewer_and_garage_index_has_required_filters(self) -> None:
        self.assertEqual(len(self.index["vehicles"]), len(self.records))
        by_id = {r["vehicle_id"]: r for r in self.records}
        for entry in self.index["vehicles"]:
            r = by_id[entry["vehicle_id"]]
            self.assertEqual(entry["asset_id"], r["asset_id"])
            self.assertTrue(str(entry["glb"]["asset_url"]).startswith(RELEASE_PREFIX))
            self.assertIs(entry["glb"]["x_ray_ready"], False)
            self.assertEqual(entry["global_classification"], r["global_classification"])
            self.assertEqual(entry["availability_groups"], r["availability_groups"])
            for field in ("brand", "model", "generation", "year", "category", "source_id"):
                self.assertIn(field, entry)
        viewer = (ROOT / "viewer" / "index.html").read_text(encoding="utf-8")
        for control in ("vModel", "vGeneration", "vClass", "vLicenceGroup", "vBody", "vPoly", "vQuality", "vehicleSearch"):
            self.assertIn(control, viewer)
        garage = (ROOT / "garage" / "index.html").read_text(encoding="utf-8")
        self.assertIn("GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_index.json", garage)
        for control in ("gBrand", "gClass", "gLicenseGroup", "gPoly", "gQuality"):
            self.assertIn(control, garage)

    def test_required_reports_exist_with_counts(self) -> None:
        for name in ("GLOBAL_VEHICLE_COVERAGE_REPORT.md", "GLOBAL_VEHICLE_MISSING_MODELS.md",
                     "GLOBAL_ASSET_SOURCE_REPORT.md", "GLOBAL_GLB_QUALITY_REPORT.md",
                     "GLOBAL_LICENSE_REPORT.md", "GLOBAL_ACQUISITION_REPORT.md"):
            self.assertTrue((REPORTS / name).is_file(), name)
            self.assertGreater((REPORTS / name).stat().st_size, 0, name)
        for name in ("global_license_report.json", "global_quality_report.json",
                     "global_acquisition_report.json", "global_coverage_report.json",
                     "global_release_asset_manifest.json", "global_release_upload_files.json"):
            self.assertTrue((REPORTS / name).is_file(), name)
        coverage = (REPORTS / "GLOBAL_VEHICLE_COVERAGE_REPORT.md").read_text(encoding="utf-8")
        for token in ("Total real vehicle models", "Complete real vehicle models", "Partial real vehicle models",
                      "Generic models", "Concept/fictional models", "Unique manufacturers",
                      "Unique generations", "Unique model years", "Missing catalog vehicles", "Verified GLB bytes"):
            self.assertIn(token, coverage)
        license_text = (REPORTS / "GLOBAL_LICENSE_REPORT.md").read_text(encoding="utf-8")
        for group in ("commercial_use_permitted", "non_commercial_only", "attribution_required", "share_alike_required"):
            self.assertIn(group, license_text)
        self.assertGreaterEqual(len(self.sources["acquisition_sources"]), 2)
        self.assertGreaterEqual(len(self.sources["source_discovery"]["github_search_queries"]), 1)


if __name__ == "__main__":
    unittest.main()
