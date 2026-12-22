"""Offline tests for the Phase 3 global automotive completion pipeline and reports.

These tests validate the committed registry, the new Phase 3 records, actual
release manifest consistency, strict licences, quality/X-Ray classification,
the exact 10 report deliverables, viewer/garage filters and source discovery.
They never download a model.
"""
from __future__ import annotations

import json
import subprocess
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GLOBAL = ROOT / "GLOBAL_VEHICLE_ASSETS"
MANIFESTS = GLOBAL / "MANIFESTS"
REPORTS = GLOBAL / "REPORTS"
TOOLS = ROOT / "07_TOOLS_AND_CONVERSION" / "Real_Vehicles"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
import phase3_engine as p3  # noqa: E402

PHASE3_TAG = "global-vehicle-glb-v3"
PHASE3_ORIGIN = "global_completion_phase3"
RELEASE_PREFIX = "https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/download/"
REPORT_FILES = [
    "GLOBAL_AUTOMOTIVE_FINAL_COMPLETION_REPORT.md",
    "REAL_VEHICLE_COVERAGE_REPORT.md",
    "MISSING_VEHICLE_GENERATIONS_REPORT.md",
    "SOURCE_DISCOVERY_REPORT.md",
    "ACQUISITION_REPORT.md",
    "GLB_QUALITY_REPORT.md",
    "LICENCE_CLASSIFICATION_REPORT.md",
    "X_RAY_READINESS_REPORT.md",
    "VIEWER_GARAGE_VALIDATION_REPORT.md",
    "BLOCKED_ASSETS_REPORT.md",
]
STRICT_GROUPS = {"COMMERCIAL_ALLOWED", "NON_COMMERCIAL_ONLY", "UNKNOWN_OR_UNVERIFIED"}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class Phase3VehicleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = load(MANIFESTS / "global_vehicle_manifest.json")
        cls.snapshot = load(MANIFESTS / "global_phase3_previous_manifest.json")
        cls.index = load(MANIFESTS / "global_vehicle_index.json")
        cls.report = load(REPORTS / "global_vehicle_phase3_report.json")
        cls.release = load(REPORTS / "global_phase3_release_asset_manifest.json")
        cls.uploads = load(REPORTS / "global_phase3_release_upload_files.json")
        cls.discovery = load(MANIFESTS / "global_phase3_discovery.json")
        cls.recon = load(MANIFESTS / "global_phase0_reconciliation.json")
        cls.sources = load(MANIFESTS / "global_asset_sources.json")
        cls.records = cls.manifest["vehicles"]
        cls.counts = cls.manifest["counts"]
        cls.phase3_records = [r for r in cls.records if r.get("asset_origin") == PHASE3_ORIGIN]
        cls.phase3_real = [r for r in cls.phase3_records if r.get("real_production_vehicle") is True]

    def test_phase3_validator_passes(self) -> None:
        result = subprocess.run(
            [sys.executable, str(TOOLS / "validate_global_phase3_registry.py"),
             "--release-tag", PHASE3_TAG],
            cwd=ROOT, capture_output=True, text=True, timeout=240, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + "\n" + result.stderr)
        self.assertIn("PASSED", result.stdout)
        validation = load(REPORTS / "global_phase3_validation_report.json")
        self.assertEqual(validation["status"], "passed")
        self.assertEqual(validation["errors"], [])

    def test_pipeline_and_validator_help(self) -> None:
        for script in ("acquire_global_vehicles_phase3.py", "validate_global_phase3_registry.py"):
            result = subprocess.run([sys.executable, str(TOOLS / script), "--help"],
                                    cwd=ROOT, capture_output=True, text=True, timeout=60, check=False)
            self.assertEqual(result.returncode, 0, result.stdout + "\n" + result.stderr)

    def test_previous_snapshot_is_preserved(self) -> None:
        previous = self.snapshot["vehicles"]
        self.assertGreaterEqual(len(previous), 427)
        by_id = {r["vehicle_id"]: r for r in self.records}
        for old in previous:
            new = by_id.get(old["vehicle_id"])
            self.assertIsNotNone(new, old["vehicle_id"])
            for key in ("asset_id", "sha256", "size_bytes", "licence", "asset_url", "source_id",
                        "source_candidate_id", "release_tag", "filename", "classification",
                        "global_classification", "real_production_vehicle", "authenticity_evidence",
                        "licence_evidence", "availability_groups", "classifications"):
                self.assertEqual(new.get(key), old.get(key), f"{old['vehicle_id']}:{key}")
            self.assertIs(new.get("x_ray_ready"), False)

    def test_phase3_real_acquisition_is_actual(self) -> None:
        self.assertGreater(len(self.phase3_records), 0)
        self.assertGreater(len(self.phase3_real), 0)
        self.assertEqual(int(self.counts["phase3_new_records"]), len(self.phase3_records))
        self.assertEqual(int(self.counts["phase3_new_real_vehicle_models"]), len(self.phase3_real))
        self.assertEqual(int(self.counts["total_records"]), len(self.records))
        self.assertEqual(int(self.counts["total_real_vehicle_models"]),
                         sum(1 for r in self.records if r.get("real_production_vehicle") is True))
        self.assertEqual(int(self.counts["verified_glb_bytes"]),
                         sum(int(r.get("size_bytes") or 0) for r in self.records))
        self.assertGreater(int(self.counts["phase3_new_glb_bytes"]), 0)
        shas = [r["sha256"] for r in self.records]
        self.assertEqual(len(shas), len(set(shas)))
        for r in self.phase3_records:
            self.assertEqual(r["release_tag"], PHASE3_TAG)
            self.assertTrue(r["asset_url"].startswith(RELEASE_PREFIX + PHASE3_TAG + "/"))
            self.assertTrue(r["filename"].endswith(".glb"))
            self.assertTrue(r["source_url"].startswith("https://"))
            self.assertTrue(r["download_url"].startswith("https://"))
            self.assertGreater(int(r["size_bytes"]), 0)
            self.assertGreater(int(r["triangle_count"]), 0)
            self.assertIs(r["x_ray_ready"], False)
            self.assertIn(r["quality_class"], {"A", "B", "C", "D"})
            self.assertIn(r["license_group"], STRICT_GROUPS)
            self.assertIn("mechanical_completeness", r)
            self.assertIn("strict_complete_checks", r)
            self.assertTrue(r["strict_complete_checks"]["glb_container_valid"])
            self.assertTrue(r["strict_complete_checks"]["geometry_valid"])
            if r["real_production_vehicle"] is True:
                checks = r["strict_complete_checks"]
                strict = bool(checks) and all(bool(v) for v in checks.values() if isinstance(v, bool))
                expected = "COMPLETE_REAL_VEHICLE" if strict else "PARTIAL_REAL_VEHICLE"
                self.assertEqual(r["global_classification"], expected)
                self.assertEqual(r["quality_class"] in {"A", "B", "C"}, strict)
            else:
                self.assertIn(r["global_classification"], {"GENERIC_VEHICLE", "CONCEPT_VEHICLE"})
                self.assertEqual(r["quality_class"], "D")
        self.assertGreater(len(self.release["assets"]), 0)
        self.assertEqual(self.release["release_tag"], PHASE3_TAG)
        self.assertEqual(len(self.release["assets"]), len(self.phase3_records))
        self.assertEqual({a["asset_name"] for a in self.release["assets"]},
                         {r["release_asset_name"] for r in self.phase3_records})
        self.assertLessEqual({u["asset_name"] for u in self.uploads["uploads"]},
                             {a["asset_name"] for a in self.release["assets"]})
        self.assertEqual(self.report["release_tag"], PHASE3_TAG)
        self.assertEqual(int(self.report["counts"]["phase3_new_records"]), len(self.phase3_records))
        self.assertEqual(int(self.report["counts"]["phase3_new_real_vehicles"]), len(self.phase3_real))

    def test_unknown_licences_are_never_assumed_permitted(self) -> None:
        for r in self.phase3_records:
            if r["licence"] == "UNKNOWN":
                self.assertEqual(r["license_group"], "UNKNOWN_OR_UNVERIFIED")
                self.assertIsNone(r["commercial_use_allowed"])
                self.assertIsNone(r["redistribution_allowed"])
                self.assertIn("unknown_or_unverified", r["availability_groups"])
                self.assertEqual(r["licence_class"], "unknown_or_unverified")
            else:
                self.assertEqual(r["licence_class"] in {"commercial_permitted", "non_commercial_only"}, True)
            self.assertTrue(str(r["licence_evidence"]).strip())
            self.assertTrue(str(r["authenticity_evidence"]).strip())

    def test_exact_10_reports_and_required_evidence(self) -> None:
        for name in REPORT_FILES:
            path = REPORTS / name
            self.assertTrue(path.is_file(), name)
            self.assertGreater(path.stat().st_size, 500, name)
        self.assertEqual(set(self.report["deliverables"].keys()), set(REPORT_FILES))
        final = (REPORTS / "GLOBAL_AUTOMOTIVE_FINAL_COMPLETION_REPORT.md").read_text(encoding="utf-8").lower()
        for token in ("total catalog vehicles", "real vehicles with glbs", "complete exterior models",
                      "partial models", "generic assets", "concept assets", "missing vehicles",
                      "missing generations", "downloaded and validated glb", "commercially permitted",
                      "unknown-licence", "x-ray ready", "release url", "commit sha", "ci",
                      "remaining limitations", "reconciliation", "not complete"):
            self.assertIn(token, final)
        coverage = (REPORTS / "REAL_VEHICLE_COVERAGE_REPORT.md").read_text(encoding="utf-8").lower()
        for token in ("total catalog vehicles", "real vehicles with glbs", "complete exterior models",
                      "partial models", "generic assets", "concept assets", "coverage matrix"):
            self.assertIn(token, coverage)
        licence = (REPORTS / "LICENCE_CLASSIFICATION_REPORT.md").read_text(encoding="utf-8")
        for token in ("Commercially permitted", "Non-commercial only", "Unknown/unverified",
                      "never assumed commercial", "UNKNOWN_OR_UNVERIFIED"):
            self.assertIn(token, licence)
        xray = (REPORTS / "X_RAY_READINESS_REPORT.md").read_text(encoding="utf-8")
        for token in ("Actual X-Ray Ready vehicles", "X-Ray Ready", "Readiness scale", "x_ray_ready: false"):
            self.assertIn(token, xray)
        blocked = (REPORTS / "BLOCKED_ASSETS_REPORT.md").read_text(encoding="utf-8")
        for token in ("ArnayG/redline", "Sketchfab", "Poly Pizza", "FBX", "tevy", "not missing coverage"):
            self.assertIn(token, blocked)
        self.assertTrue(self.recon["authoritative_manifest"].endswith("global_vehicle_manifest.json"))
        self.assertGreaterEqual(len(self.recon["findings"]), 3)

    def test_source_discovery_and_blocked_sources(self) -> None:
        meta = self.discovery["meta"]
        self.assertGreaterEqual(len(meta.get("github_search_queries") or []), 1)
        health = self.manifest.get("source_health") or []
        self.assertGreaterEqual(len(health), 8)
        self.assertGreaterEqual(sum(1 for s in health if str(s.get("health_status") or "").startswith("blocked")), 5)
        for entry in health:
            self.assertIs(entry["treated_as_missing"], False)
            self.assertTrue(entry["health_status"])
            self.assertIn("rate_limit_policy", entry)
        self.assertGreaterEqual(len(self.sources["source_discovery"]["github_search_queries"]), 1)

    def test_viewer_and_garage_phase3_filters(self) -> None:
        viewer = (ROOT / "viewer" / "index.html").read_text(encoding="utf-8")
        for token in ("vQualityClass", "vXray", "vQuality", "vLicenseGroup", "vBody", "vPoly",
                      "vModel", "vGeneration", "vClass", "vehicleSearch", "Show more", "lazy"):
            self.assertIn(token, viewer)
        garage = (ROOT / "garage" / "index.html").read_text(encoding="utf-8")
        for token in ("gQualityClass", "gXray", "gBrand", "gClass", "gLicenseGroup", "gPoly",
                      "gQuality", "vehicleSearch", "Show more", "global_vehicle_index.json"):
            self.assertIn(token, garage)
        by_id = {e["vehicle_id"]: e for e in self.index["vehicles"] if isinstance(e, dict)}
        self.assertEqual(len(by_id), len(self.records))
        for r in self.phase3_records:
            entry = by_id[r["vehicle_id"]]
            self.assertEqual(entry["quality_class"], r["quality_class"])
            self.assertEqual(int(entry["x_ray_score"]), int(r["x_ray_score"]))
            self.assertIs(entry["glb"]["x_ray_ready"], False)
            self.assertEqual(entry["glb"]["asset_url"], r["asset_url"])

    def test_phase3_engine_classification_helpers(self) -> None:
        self.assertEqual(p3.licence_class_for({"license_id": "CC0-1.0", "licence": "CC0-1.0"})[0], "commercial_permitted")
        self.assertEqual(p3.licence_class_for({"license_id": "CC-BY-NC-4.0", "licence": "CC-BY-NC-4.0"})[0], "non_commercial_only")
        self.assertEqual(p3.licence_class_for({"license_id": None, "licence": "UNKNOWN"})[0], "unknown_or_unverified")
        fake = types.SimpleNamespace(valid=True, triangles=20000, meshes=9, materials=5, textures=2,
                                     images=0, parts=["body", "wheel_fl", "wheel_fr", "wheel_rl",
                                                      "wheel_rr", "rim_fl", "rim_fr", "glass", "trim"])
        checks = {"glb_container_valid": True, "geometry_valid": True}
        self.assertEqual(p3.quality_class_for(fake, checks, True, True), "A")
        fake2 = types.SimpleNamespace(valid=True, triangles=1500, meshes=2, materials=2, textures=0,
                                      images=0, parts=["body", "wheel_fl"])
        self.assertEqual(p3.quality_class_for(fake2, checks, True, True), "C")
        self.assertEqual(p3.quality_class_for(fake2, checks, False, True), "D")
        self.assertEqual(p3.quality_class_for(fake2, checks, True, False), "D")
        mech = p3.mechanical_completeness_for(fake, True)
        xray = p3.x_ray_assessment_for(fake, True, mech)
        self.assertIn(xray["x_ray_score"], {1, 2, 3, 4, 5})
        self.assertIs(xray["x_ray_ready"], False)
        self.assertEqual(p3.x_ray_assessment_for(fake2, False, mech)["x_ray_score"], 0)


if __name__ == "__main__":
    unittest.main()
