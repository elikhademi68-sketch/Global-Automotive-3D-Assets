"""Offline tests for the Phase 5 global vehicle GLB multi-source acquisition campaign.

They validate the committed manifest/index, the new Phase 5 records, the Khronos
generic sample evidence, licence and quality classifications, the exact 10 report
deliverables, the release manifests (Phase 4 and earlier preserved), the Phase 3 and
Phase 4 validators after Phase 5, and the real headless-browser rendering evidence.
They never download a model.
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
TOOLS = ROOT / "07_TOOLS_AND_CONVERSION" / "Real_Vehicles"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
import phase2_engine as eng  # noqa: E402
import phase4_engine as p4  # noqa: E402
import phase5_engine as p5  # noqa: E402

PHASE5_TAG = "global-vehicle-glb-v5"
PHASE5_ORIGIN = "global_completion_phase5"
KHRONOS_SOURCE_ID = "github-khronos-gltf-sample-assets"
RELEASE_PREFIX = "https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/download/"
REPORT_FILES = [
    "PHASE5_FINAL_COMPLETION_REPORT.md",
    "PHASE5_VEHICLE_COVERAGE_REPORT.md",
    "PHASE5_BRAND_COVERAGE_REPORT.md",
    "PHASE5_GENERATION_COVERAGE_REPORT.md",
    "PHASE5_SOURCE_DISCOVERY_REPORT.md",
    "PHASE5_BULK_ACQUISITION_REPORT.md",
    "PHASE5_GLB_QUALITY_REPORT.md",
    "PHASE5_LICENCE_CLASSIFICATION_REPORT.md",
    "PHASE5_FAILED_ACQUISITION_REPORT.md",
    "PHASE5_REMAINING_MISSING_VEHICLES_REPORT.md",
]
ALLOWED_LICENCES = {"CC-BY-4.0", "CC-BY-SA-4.0", "CC0-1.0", "CC-BY-NC-4.0", "CC-BY-NC-SA-4.0",
                    "MIT", "Apache-2.0", "MPL-2.0", "UNKNOWN"}
STRICT_GROUPS = {"COMMERCIAL_ALLOWED", "NON_COMMERCIAL_ONLY", "UNKNOWN_OR_UNVERIFIED"}
ALLOWED_FAMILIES = {"github_sample_assets_library", "github_dynamic_discovery", "bulk_archive_library",
                    "github_release_zip", "github_curated_repository"}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class Phase5VehicleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = load(MANIFESTS / "global_vehicle_manifest.json")
        cls.snapshot = load(MANIFESTS / "global_phase5_previous_manifest.json")
        cls.prev_catalog = load(MANIFESTS / "global_phase5_previous_catalog.json")
        cls.prev_missing = load(MANIFESTS / "global_phase5_previous_missing.json")
        cls.index = load(MANIFESTS / "global_vehicle_index.json")
        cls.report = load(REPORTS / "global_vehicle_phase5_report.json")
        cls.phase4_report = load(REPORTS / "global_vehicle_phase4_report.json")
        cls.release = load(REPORTS / "global_phase5_release_asset_manifest.json")
        cls.uploads = load(REPORTS / "global_phase5_release_upload_files.json")
        cls.checksums = load(REPORTS / "global_phase5_release_checksums.json")
        cls.browser = load(REPORTS / "global_phase5_browser_check.json")
        cls.validation = load(REPORTS / "global_phase5_validation_report.json")
        cls.discovery = load(MANIFESTS / "global_phase5_discovery.json")
        cls.classified = load(MANIFESTS / "global_phase5_classified.json")
        cls.recon = load(MANIFESTS / "global_phase0_reconciliation_phase5.json")
        cls.sources = load(MANIFESTS / "global_asset_sources.json")
        cls.registry = load(TOOLS / "source_registry.json")
        cls.records = cls.manifest["vehicles"]
        cls.counts = cls.manifest["counts"]
        cls.phase5_records = [r for r in cls.records if r.get("asset_origin") == PHASE5_ORIGIN]
        cls.phase5_real = [r for r in cls.phase5_records if r.get("real_production_vehicle") is True]
        cls.phase4_records = [r for r in cls.records if r.get("asset_origin") == "global_completion_phase4"]
        cls.khronos_records = [r for r in cls.phase5_records if r.get("source_id") == KHRONOS_SOURCE_ID]

    def test_phase5_validator_passes(self) -> None:
        result = subprocess.run(
            [sys.executable, str(TOOLS / "validate_global_phase5_registry.py"),
             "--release-tag", PHASE5_TAG],
            cwd=ROOT, capture_output=True, text=True, timeout=300, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + "\n" + result.stderr)
        self.assertIn("PASSED", result.stdout)
        self.assertEqual(self.validation["status"], "passed")
        self.assertEqual(self.validation["errors"], [])

    def test_phase4_and_phase3_validators_still_pass(self) -> None:
        # Phase 5 appends records and replaces the shared manifest, index, catalog,
        # missing list and source-health evidence; the earlier validators must still
        # pass against the current manifests and their own frozen reports.
        result4 = subprocess.run(
            [sys.executable, str(TOOLS / "validate_global_phase4_registry.py"),
             "--release-tag", "global-vehicle-glb-v4"],
            cwd=ROOT, capture_output=True, text=True, timeout=300, check=False,
        )
        self.assertEqual(result4.returncode, 0, result4.stdout + "\n" + result4.stderr)
        self.assertIn("PASSED", result4.stdout)
        result3 = subprocess.run(
            [sys.executable, str(TOOLS / "validate_global_phase3_registry.py"),
             "--release-tag", "global-vehicle-glb-v3"],
            cwd=ROOT, capture_output=True, text=True, timeout=300, check=False,
        )
        self.assertEqual(result3.returncode, 0, result3.stdout + "\n" + result3.stderr)
        self.assertIn("PASSED", result3.stdout)
        self.assertGreaterEqual(len(self.phase4_records), 200)

    def test_pipeline_and_validator_help(self) -> None:
        for script in ("acquire_global_vehicles_phase5.py", "validate_global_phase5_registry.py",
                       "phase5_engine.py", "phase5_reports.py"):
            result = subprocess.run([sys.executable, str(TOOLS / script), "--help"],
                                    cwd=ROOT, capture_output=True, text=True, timeout=60, check=False)
            self.assertEqual(result.returncode, 0, script + "\n" + result.stdout + "\n" + result.stderr)

    def test_previous_records_are_preserved(self) -> None:
        previous = self.snapshot["vehicles"]
        self.assertGreaterEqual(len(previous), 1002)
        by_id = {r["vehicle_id"]: r for r in self.records}
        for old in previous:
            new = by_id.get(old["vehicle_id"])
            self.assertIsNotNone(new, old["vehicle_id"])
            for key in ("asset_id", "sha256", "size_bytes", "licence", "asset_url", "source_id",
                        "source_candidate_id", "release_tag", "filename", "classification",
                        "global_classification", "real_production_vehicle", "authenticity_evidence",
                        "licence_evidence", "availability_groups", "classifications",
                        "quality_class", "x_ray_score", "phase4_quality_grade"):
                self.assertEqual(new.get(key), old.get(key), f"{old['vehicle_id']}:{key}")
            self.assertIs(new.get("x_ray_ready"), False)

    def test_phase5_real_acquisition_is_actual(self) -> None:
        self.assertGreaterEqual(len(self.phase5_records), 1)
        self.assertEqual(int(self.counts["phase5_new_records"]), len(self.phase5_records))
        self.assertEqual(int(self.counts["phase5_new_real_vehicle_models"]), len(self.phase5_real))
        self.assertEqual(int(self.counts["total_records"]), len(self.records))
        self.assertEqual(int(self.counts["total_real_vehicle_models"]),
                         sum(1 for r in self.records if r.get("real_production_vehicle") is True))
        self.assertEqual(int(self.counts["verified_glb_bytes"]),
                         sum(int(r.get("size_bytes") or 0) for r in self.records))
        self.assertGreater(int(self.counts["phase5_new_glb_bytes"]), 0)
        self.assertGreater(int(self.counts["total_records"]), len(self.snapshot["vehicles"]))
        shas = [r["sha256"] for r in self.records]
        self.assertEqual(len(shas), len(set(shas)))
        families = {str(r.get("acquisition_source_family") or "") for r in self.phase5_records}
        self.assertTrue(families <= ALLOWED_FAMILIES, sorted(families))
        for r in self.phase5_records:
            self.assertEqual(r["asset_origin"], PHASE5_ORIGIN)
            self.assertEqual(r["release_tag"], PHASE5_TAG)
            self.assertTrue(r["asset_url"].startswith(RELEASE_PREFIX + PHASE5_TAG + "/"))
            self.assertTrue(r["filename"].endswith(".glb"))
            self.assertTrue(r["source_url"].startswith("https://"))
            self.assertTrue(r["download_url"].startswith("https://"))
            self.assertGreater(int(r["size_bytes"]), 0)
            self.assertGreater(int(r["triangle_count"]), 0)
            self.assertGreater(int(r["mesh_count"]), 0)
            self.assertIsInstance(r["bounding_box"], dict)
            self.assertTrue(r["bounding_box"])
            self.assertIs(r["x_ray_ready"], False)
            self.assertIn(r["quality_class"], {"A", "B", "C", "D"})
            self.assertIn(r["phase5_quality_grade"], {"A", "B", "C", "D"})
            self.assertEqual(r["phase5_quality_grade"], p4.phase4_quality_grade(r))
            self.assertIn(r["license_group"], STRICT_GROUPS)
            self.assertIn("mechanical_completeness", r)
            self.assertIsInstance(r["strict_complete_checks"], dict)
            self.assertTrue(r["strict_complete_checks"]["glb_container_valid"])
            self.assertTrue(str(r.get("thumbnail_path") or "").strip())
            self.assertIn("/phase5/", str(r["thumbnail_path"]).replace("\\", "/"))
            self.assertTrue((ROOT / str(r["thumbnail_path"])).is_file(), r["thumbnail_path"])
            checks = r["strict_complete_checks"]
            strict = bool(checks) and all(bool(v) for v in checks.values() if isinstance(v, bool))
            expected = "COMPLETE_REAL_VEHICLE" if strict else "PARTIAL_REAL_VEHICLE"
            if r["real_production_vehicle"] is True:
                self.assertEqual(r["global_classification"], expected)
                if strict:
                    self.assertIn(r["phase5_quality_grade"], {"A", "B"})
                    self.assertTrue(checks.get("geometry_valid"))
            else:
                self.assertIn(r["global_classification"], {"GENERIC_VEHICLE", "CONCEPT_VEHICLE"})
                self.assertIn(r["phase5_quality_grade"], {"C", "D"})
            if r["global_classification"] == "GENERIC_VEHICLE":
                self.assertIn(r["brand"], {"Generic", "Genérico"})
                self.assertIs(r["real_production_vehicle"], False)
        self.assertEqual(len(self.release["assets"]), len(self.phase5_records))
        self.assertEqual(self.release["release_tag"], PHASE5_TAG)
        self.assertTrue({"asset_name", "sha256", "asset_url", "vehicle_id"} <= set(self.release["assets"][0].keys()))
        self.assertEqual({a["asset_name"] for a in self.release["assets"]},
                         {r["release_asset_name"] for r in self.phase5_records})
        self.assertLessEqual({u["asset_name"] for u in self.uploads["uploads"]},
                             {a["asset_name"] for a in self.release["assets"]})
        self.assertEqual(self.checksums["release_tag"], PHASE5_TAG)
        checksum_map = self.checksums["checksums"]
        for r in self.phase5_records:
            self.assertEqual(checksum_map.get(r["release_asset_name"]), r["sha256"])
        self.assertEqual(self.report["release_tag"], PHASE5_TAG)
        self.assertEqual(int(self.report["counts"]["phase5_new_records"]), len(self.phase5_records))
        self.assertEqual(int(self.report["counts"]["phase5_new_real_vehicles"]), len(self.phase5_real))
        self.assertIs(self.report["coverage_complete"], False)
        self.assertEqual(int(self.classified["counts"]["total"]), len(self.records))

    def test_khronos_generic_samples_never_real(self) -> None:
        self.assertGreaterEqual(len(self.khronos_records), 1)
        for r in self.khronos_records:
            self.assertEqual(r["acquisition_source_family"], "github_sample_assets_library")
            self.assertIs(r["real_production_vehicle"], False)
            self.assertEqual(r["global_classification"], "GENERIC_VEHICLE")
            self.assertEqual(r["brand"], "Generic")
            self.assertEqual(r["source_kind"], "github_curated_generic_sample_model")
            self.assertIn("README.md", r["licence_evidence"])
            self.assertIn("README.md", r["authenticity_evidence"])
            self.assertIn("sample", r["authenticity_evidence"].lower())
            self.assertIn(r["licence"], ALLOWED_LICENCES)
        for r in self.records:
            if r.get("global_classification") == "GENERIC_VEHICLE":
                self.assertIsNot(r.get("real_production_vehicle"), True, r.get("vehicle_id"))
        self.assertEqual(p5.KHRONOS_MODELS, ["CesiumMilkTruck", "CarConcept", "ToyCar"])

    def test_generic_is_never_counted_real(self) -> None:
        self.assertGreaterEqual(len(self.phase4_records), 200)
        self.assertEqual(int(self.counts["phase4_new_records"]), len(self.phase4_records))
        for r in self.phase5_records:
            if r.get("brand") in {"Generic", "Genérico"} or r.get("global_classification") == "GENERIC_VEHICLE":
                self.assertIsNot(r.get("real_production_vehicle"), True, r.get("vehicle_id"))
        self.assertEqual(len(self.records),
                         len([r for r in self.records if r.get("real_production_vehicle") is True])
                         + sum(1 for r in self.records if r.get("global_classification") == "GENERIC_VEHICLE")
                         + sum(1 for r in self.records if r.get("global_classification") == "CONCEPT_VEHICLE"))

    def test_old_releases_are_preserved(self) -> None:
        v4 = load(REPORTS / "global_phase4_release_asset_manifest.json")
        v3 = load(REPORTS / "global_phase3_release_asset_manifest.json")
        v2 = load(REPORTS / "global_release_asset_manifest_v2.json")
        v1 = load(REPORTS / "global_release_asset_manifest_v1.json")
        self.assertEqual(v4["release_tag"], "global-vehicle-glb-v4")
        self.assertEqual(len(v4["assets"]), 563)
        self.assertEqual(v3["release_tag"], "global-vehicle-glb-v3")
        self.assertEqual(len(v3["assets"]), 12)
        self.assertEqual(v2["release_tag"], "global-vehicle-glb-v2")
        self.assertEqual(len(v2["assets"]), 85)
        self.assertEqual(v1["release_tag"], "global-vehicle-glb-v1")
        self.assertEqual(len(v1["assets"]), 167)
        v4_names = {a["asset_name"] for a in v4["assets"]}
        self.assertFalse(v4_names & {a["asset_name"] for a in self.release["assets"]})

    def test_phase4_snapshot_and_report_are_preserved(self) -> None:
        self.assertEqual(len(self.prev_catalog["vehicles"]),
                         int(self.phase4_report["counts"]["total_catalog_vehicles"]))
        self.assertEqual(len(self.prev_missing["vehicles"]),
                         int(self.phase4_report["counts"]["missing_vehicles"]))
        self.assertEqual(int(self.phase4_report["counts"]["total_records"]), len(self.snapshot["vehicles"]))
        self.assertEqual(int(self.phase4_report["counts"]["phase4_new_records"]), len(self.phase4_records))

    def test_licences_and_unknown_are_honest(self) -> None:
        self.assertIn("MPL-2.0", eng.COMMERCIAL_LICENSES)
        self.assertIn("MPL-2.0", ALLOWED_LICENCES)
        for r in self.phase5_records:
            self.assertIn(r["licence"], ALLOWED_LICENCES)
            self.assertIn(r["license_group"], STRICT_GROUPS)
            self.assertTrue(str(r["licence_evidence"]).strip())
            self.assertTrue(str(r["authenticity_evidence"]).strip())
            if r["licence"] == "UNKNOWN":
                self.assertEqual(r["license_group"], "UNKNOWN_OR_UNVERIFIED")
                self.assertIsNone(r["commercial_use_allowed"])
                self.assertIsNone(r["redistribution_allowed"])
                self.assertIn("unknown_or_unverified", r["availability_groups"])
            else:
                self.assertIs(r["redistribution_allowed"], True)
                if r["licence"] in eng.COMMERCIAL_LICENSES:
                    self.assertEqual(r["license_group"], "COMMERCIAL_ALLOWED")
                    self.assertIs(r["commercial_use_allowed"], True)
                else:
                    self.assertEqual(r["license_group"], "NON_COMMERCIAL_ONLY")
                    self.assertIs(r["commercial_use_allowed"], False)
        self.assertEqual(p5._khronos_licence("Creative Commons Attribution 4.0 International")["license_id"],
                         "CC-BY-4.0")
        self.assertEqual(p5._khronos_licence("Creative Commons Zero v1.0 Universal")["license_id"], "CC0-1.0")
        self.assertEqual(p5._khronos_licence("CC BY-SA 4.0")["license_id"], "CC-BY-SA-4.0")
        self.assertIsNone(p5._khronos_licence("All rights reserved")["license_id"])

    def test_quality_grade_helper(self) -> None:
        legacy_complete = {"real_production_vehicle": True, "global_classification": "COMPLETE_REAL_VEHICLE",
                           "triangle_count": 5000, "bounding_box": {"plausible_car_size": True}}
        self.assertEqual(p4.phase4_quality_grade(legacy_complete), "B")
        legacy_generic = {"real_production_vehicle": False, "global_classification": "GENERIC_VEHICLE",
                          "triangle_count": 5000, "bounding_box": {"plausible_car_size": True}}
        self.assertEqual(p4.phase4_quality_grade(legacy_generic), "C")
        self.assertEqual(p4.phase4_quality_grade({"triangle_count": 0}), "D")
        strict_a = {"real_production_vehicle": True, "quality_class": "A", "triangle_count": 20000,
                    "strict_complete_checks": {"glb_container_valid": True, "geometry_valid": True}}
        self.assertEqual(p4.phase4_quality_grade(strict_a), "A")
        for r in self.phase5_records:
            self.assertEqual(r["phase5_quality_grade"], p4.phase4_quality_grade(r))

    def test_exact_10_reports_and_required_evidence(self) -> None:
        for name in REPORT_FILES:
            path = REPORTS / name
            self.assertTrue(path.is_file(), name)
            self.assertGreater(path.stat().st_size, 500, name)
        self.assertEqual(set(self.report["deliverables"].keys()), set(REPORT_FILES))
        final = (REPORTS / "PHASE5_FINAL_COMPLETION_REPORT.md").read_text(encoding="utf-8")
        for token in ("Before and after", "Unique real vehicles with GLB", "Complete exterior production vehicles",
                      "Partial production vehicles", "New manufacturers", "New vehicle models",
                      "New generations and facelifts", "Generic assets", "Concept assets",
                      "Total validated GLBs", "Total acquired bytes", "Commercially permitted assets",
                      "Non-commercial assets", "Unknown licence assets", "Failed acquisitions",
                      "Remaining missing vehicles", "Release URL", "Commit SHA", "Preview",
                      "remaining limitations", "not complete", "Headless-browser", "CI: `passed`"):
            self.assertIn(token.lower(), final.lower(), token)
        coverage = (REPORTS / "PHASE5_VEHICLE_COVERAGE_REPORT.md").read_text(encoding="utf-8")
        for token in ("Total real vehicle models", "Complete real vehicle models", "Partial real vehicle models",
                      "Generic models", "Concept/fictional models", "Unique manufacturers",
                      "Unique generations", "Unique model years", "Missing catalog vehicles",
                      "Verified GLB bytes", "Total catalog vehicles", "Real vehicles with GLBs",
                      "Coverage matrix", "Actual X-Ray Ready vehicles"):
            self.assertIn(token, coverage, token)
        licence = (REPORTS / "PHASE5_LICENCE_CLASSIFICATION_REPORT.md").read_text(encoding="utf-8")
        for token in ("Commercially permitted", "Non-commercial only", "Unknown/unverified",
                      "never assumed commercial", "UNKNOWN_OR_UNVERIFIED", "MPL-2.0", "CC-BY-4.0",
                      "KhronosGroup/glTF-Sample-Assets"):
            self.assertIn(token.lower(), licence.lower(), token)
        quality = (REPORTS / "PHASE5_GLB_QUALITY_REPORT.md").read_text(encoding="utf-8")
        for token in ("Quality grades", "Strict Complete exterior checks", "Thumbnails",
                      "Mechanical completeness", "Phase 5 records"):
            self.assertIn(token.lower(), quality.lower(), token)
        discovery = (REPORTS / "PHASE5_SOURCE_DISCOVERY_REPORT.md").read_text(encoding="utf-8")
        for token in ("Source families explored", "Raw candidates discovered", "Source health",
                      "GitHub Repository Mining", "Bulk Archive Discovery", "Blocked"):
            self.assertIn(token.lower(), discovery.lower(), token)
        bulk = (REPORTS / "PHASE5_BULK_ACQUISITION_REPORT.md").read_text(encoding="utf-8")
        for token in ("Bulk Acquisition Report", "pedrosoandre/carros", "vevalabs/openx-assets",
                      "coopercodes/bmwGLB", "KhronosGroup/glTF-Sample-Assets", "Release archive",
                      "Total acquired bytes"):
            self.assertIn(token.lower(), bulk.lower(), token)
        remaining = (REPORTS / "PHASE5_REMAINING_MISSING_VEHICLES_REPORT.md").read_text(encoding="utf-8")
        for token in ("Remaining missing vehicles", "Missing catalog vehicles", "Missing generations",
                      "not claimed complete"):
            self.assertIn(token.lower(), remaining.lower(), token)

    def test_bulk_discovery_and_blocked_sources(self) -> None:
        meta = self.discovery["meta"]
        self.assertGreaterEqual(len(meta.get("github_search_queries") or []), 1)
        self.assertGreaterEqual(len(self.discovery.get("candidates") or []), 1)
        self.assertGreaterEqual(len(self.discovery.get("sources") or []), 4)
        self.assertIn("khronos_sample_candidates", meta)
        self.assertGreaterEqual(len(self.khronos_records), 1)
        health = [s for s in self.manifest.get("source_health") or [] if isinstance(s, dict)]
        self.assertGreaterEqual(len(health), 10)
        by_source = {str(s.get("source_id")): s for s in health}
        for sid in ("github-pedrosoandre-carros", "github-vevalabs-openx-assets",
                    "github-coopercodes-bmwglb", KHRONOS_SOURCE_ID):
            self.assertIn(sid, by_source, sid)
            self.assertGreater(int(by_source[sid].get("candidates_found") or 0), 0, sid)
        self.assertGreater(int(by_source["github-pedrosoandre-carros"].get("candidates_found") or 0), 200)
        for sid in ("erfanmo77-gltf-research-scenes", "robdegeorge-octave", "yassinsolim-nordschleife-racer",
                    "sketchfab-poly-pizza-etc"):
            self.assertIn(sid, by_source, sid)
        blocked = [s for s in health if "blocked" in str(s.get("health_status") or "")
                   or "deferred" in str(s.get("health_status") or "")]
        self.assertGreaterEqual(len(blocked), 5)
        for entry in health:
            self.assertIs(entry["treated_as_missing"], False)
            self.assertTrue(entry["health_status"])
            self.assertIn("rate_limit_policy", entry)
        self.assertIn("phase5_registry", self.registry)
        self.assertEqual(self.registry["phase5_registry"]["release_tag"], PHASE5_TAG)
        self.assertTrue(self.recon["authoritative_manifest"].endswith("global_vehicle_manifest.json"))
        self.assertGreaterEqual(len(self.recon.get("findings") or []), 3)
        self.assertIsInstance(self.sources.get("source_discovery"), dict)

    def test_browser_rendering_evidence(self) -> None:
        self.assertEqual(self.browser["status"], "passed")
        by_id = {r["vehicle_id"]: r for r in self.records}
        vehicle_id = self.browser["vehicle_id"]
        self.assertIn(vehicle_id, by_id)
        record = by_id[vehicle_id]
        self.assertEqual(record.get("asset_origin"), PHASE5_ORIGIN)
        self.assertEqual(self.browser["asset_id"], record["asset_id"])
        self.assertEqual(self.browser["asset_url"], record["asset_url"])
        for surface in ("viewer", "garage"):
            item = self.browser[surface]
            self.assertIs(item["loaded"], True, surface)
            self.assertIs(item["contextLost"], False, surface)
            self.assertGreater(int(item["triangles"]), 0, surface)
            self.assertGreaterEqual(int(item["uniqueColors"]), 4, surface)
            self.assertGreaterEqual(int(item["nonBlankPixels"]), 100, surface)
        self.assertGreater(int(self.browser["garage"].get("vehicleMeshes") or 0), 0)
        self.assertTrue(str(self.browser.get("viewer_screenshot") or "").strip())
        self.assertTrue(str(self.browser.get("garage_screenshot") or "").strip())
        self.assertTrue(self.report.get("browser_check"))
        self.assertIs(self.report["phase_complete"], True)
        self.assertEqual(self.report["ci_status"], "passed")
        self.assertTrue(str(self.report.get("ci_run_url") or "").strip())
        self.assertTrue(str(self.report.get("commit_sha") or "").strip())

    def test_index_and_viewer_garage_integration(self) -> None:
        by_id = {e["vehicle_id"]: e for e in self.index["vehicles"] if isinstance(e, dict)}
        self.assertEqual(len(by_id), len(self.records))
        for r in self.phase5_records:
            entry = by_id[r["vehicle_id"]]
            self.assertEqual(entry["phase5_quality_grade"], r["phase5_quality_grade"])
            self.assertEqual(entry["quality_class"], r["quality_class"])
            self.assertEqual(int(entry["x_ray_score"]), int(r["x_ray_score"]))
            self.assertIs(entry["x_ray_ready"], False)
            self.assertEqual(entry["glb"]["asset_url"], r["asset_url"])
            self.assertEqual(entry["license_group"], r["license_group"])
            self.assertEqual(entry["acquisition_source_family"], r["acquisition_source_family"])
            self.assertEqual(entry["asset_origin"], PHASE5_ORIGIN)
        viewer = (ROOT / "viewer" / "index.html").read_text(encoding="utf-8")
        for token in ("vQualityClass", "vXray", "vQuality", "vLicenseGroup", "vehicleSearch",
                      "selectVehicleRecord", "loadVehicleGlb", "glStats"):
            self.assertIn(token, viewer, token)
        garage = (ROOT / "garage" / "index.html").read_text(encoding="utf-8")
        for token in ("gQualityClass", "gXray", "gQuality", "gLicenseGroup", "vehicleSearch",
                      "selectVehicle", "renderAndPixelStats", "sceneSummary"):
            self.assertIn(token, garage, token)


if __name__ == "__main__":
    unittest.main()
