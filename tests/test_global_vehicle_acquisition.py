"""Automated tests for the global vehicle GLB expansion milestone.

This file is expanded after the first acquisition run; it validates the
committed global manifest/index and never downloads an asset.
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GLOBAL = ROOT / "GLOBAL_VEHICLE_ASSETS"
MANIFESTS = GLOBAL / "MANIFESTS"
REPORTS = GLOBAL / "REPORTS"


class GlobalVehicleAcquisitionTest(unittest.TestCase):
    def test_global_manifest_and_reports_exist(self) -> None:
        manifest_path = MANIFESTS / "global_vehicle_manifest.json"
        self.assertTrue(manifest_path.is_file())
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertGreater(manifest["counts"]["total_records"], 175)
        self.assertGreater(manifest["counts"]["total_real_vehicle_models"], 175)
        for name in ("GLOBAL_VEHICLE_COVERAGE_REPORT.md", "GLOBAL_VEHICLE_MISSING_MODELS.md",
                     "GLOBAL_ASSET_SOURCE_REPORT.md", "GLOBAL_GLB_QUALITY_REPORT.md",
                     "GLOBAL_LICENSE_REPORT.md", "GLOBAL_ACQUISITION_REPORT.md"):
            self.assertTrue((REPORTS / name).is_file(), name)


if __name__ == "__main__":
    unittest.main()
