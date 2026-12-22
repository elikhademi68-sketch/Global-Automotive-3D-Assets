"""Offline tests for the Phase 2 global vehicle pipeline and its reports.

These tests never download a model. They validate the committed registry,
strict licences, Complete checks, release manifests, reports, conversion
helpers and important failure modes.
"""
from __future__ import annotations

import base64
import json
import struct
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
import acquire_real_vehicles as base  # noqa: E402
import phase2_engine as eng  # noqa: E402

RELEASE_PREFIX = "https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets/releases/download/"
PHASE2_TAG = "global-vehicle-glb-v2"
V1_TAG = "global-vehicle-glb-v1"
STRICT_GROUPS = {"COMMERCIAL_ALLOWED", "NON_COMMERCIAL_ONLY", "UNKNOWN_OR_UNVERIFIED"}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class Phase2VehicleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = load(MANIFESTS / "global_vehicle_manifest.json")
        cls.snapshot = load(MANIFESTS / "global_phase2_previous_manifest.json")
        cls.index = load(MANIFESTS / "global_vehicle_index.json")
        cls.phase2 = load(REPORTS / "global_vehicle_phase2_report.json")
        cls.release_v1 = load(REPORTS / "global_release_asset_manifest_v1.json")
        cls.release_v2 = load(REPORTS / "global_release_asset_manifest_v2.json")
        cls.uploads = load(REPORTS / "global_release_upload_files.json")
        cls.health = load(REPORTS / "global_source_health_report.json")
        cls.records = cls.manifest["vehicles"]
        cls.counts = cls.manifest["counts"]
        cls.phase2_records = [r for r in cls.records if r.get("asset_origin") == "global_expansion_phase2"]
        cls.phase2_real = [r for r in cls.phase2_records if r.get("real_production_vehicle") is True]

    def test_phase2_validator_passes(self) -> None:
        result = subprocess.run(
            [sys.executable, str(TOOLS / "validate_global_phase2_registry.py"),
             "--release-tag", PHASE2_TAG],
            cwd=ROOT, capture_output=True, text=True, timeout=180, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + "\n" + result.stderr)
        self.assertIn("PASSED", result.stdout)

    def test_pipeline_and_validator_help(self) -> None:
        for script in ("acquire_global_vehicles_phase2.py", "validate_global_phase2_registry.py"):
            result = subprocess.run([sys.executable, str(TOOLS / script), "--help"],
                                    cwd=ROOT, capture_output=True, text=True, timeout=60, check=False)
            self.assertEqual(result.returncode, 0, result.stdout + "\n" + result.stderr)

    def test_previous_records_and_release_are_preserved(self) -> None:
        previous = self.snapshot["vehicles"]
        self.assertGreaterEqual(len(previous), 342)
        by_id = {r["vehicle_id"]: r for r in self.records}
        for old in previous:
            new = by_id.get(old["vehicle_id"])
            self.assertIsNotNone(new, old["vehicle_id"])
            for key in ("sha256", "size_bytes", "licence", "asset_url", "source_id",
                        "release_tag", "classification", "global_classification",
                        "availability_groups", "classifications"):
                self.assertEqual(new.get(key), old.get(key), f"{old['vehicle_id']}:{key}")
            self.assertIs(new.get("x_ray_ready"), False)
        old_v1 = [r for r in previous if r.get("release_tag") == V1_TAG]
        self.assertEqual(self.release_v1["release_tag"], V1_TAG)
        self.assertEqual(len(self.release_v1["assets"]), len(old_v1))
        v1_names = {a["asset_name"] for a in self.release_v1["assets"]}
        for r in old_v1:
            self.assertIn(r["release_asset_name"], v1_names)
            self.assertTrue(r["asset_url"].startswith(RELEASE_PREFIX + V1_TAG + "/"))

    def test_phase2_real_expansion_is_actual(self) -> None:
        self.assertGreater(len(self.phase2_records), 0)
        self.assertGreater(len(self.phase2_real), 0)
        self.assertGreater(self.counts["phase2_new_complete_real_vehicle_models"], 0)
        self.assertEqual(self.counts["phase2_new_real_vehicle_models"], len(self.phase2_real))
        self.assertEqual(self.counts["phase2_new_records"], len(self.phase2_records))
        self.assertEqual(self.counts["total_records"], len(self.records))
        self.assertEqual(self.counts["verified_glb_bytes"],
                         sum(int(r.get("size_bytes") or 0) for r in self.records))
        self.assertGreater(self.counts["phase2_new_glb_bytes"], 0)
        self.assertGreater(self.counts["total_real_vehicle_models"], 230)
        self.assertIsInstance(self.counts["phase2_new_real_brands_list"], list)
        self.assertIsInstance(self.counts["phase2_new_generations_list"], list)
        for r in self.phase2_records:
            self.assertEqual(r["release_tag"], PHASE2_TAG)
            self.assertTrue(r["asset_url"].startswith(RELEASE_PREFIX + PHASE2_TAG + "/"))
            self.assertTrue(r["release_asset_name"].endswith(".glb"))
            self.assertTrue(r["sha256"])
            self.assertTrue(r["source_url"].startswith("https://"))
            self.assertTrue(str(r["licence_evidence"]).strip())
            self.assertTrue(str(r["authenticity_evidence"]).strip())
        self.assertGreater(len(self.release_v2["assets"]), 0)
        self.assertEqual(len(self.release_v2["assets"]), len(self.phase2_records))
        self.assertEqual({a["asset_name"] for a in self.release_v2["assets"]},
                         {r["release_asset_name"] for r in self.phase2_records})
        self.assertLessEqual({u["asset_name"] for u in self.uploads["uploads"]},
                             {a["asset_name"] for a in self.release_v2["assets"]})

    def test_unknown_license_is_a_separate_strict_group(self) -> None:
        for r in self.records:
            self.assertIn(r["license_group"], STRICT_GROUPS)
            if r["licence"] == "UNKNOWN":
                self.assertEqual(r["license_group"], "UNKNOWN_OR_UNVERIFIED")
                self.assertIsNone(r["commercial_use_allowed"])
                self.assertIsNone(r["redistribution_allowed"])
                self.assertNotIn("commercial_use_permitted", r["availability_groups"])
                self.assertIn("unknown_or_unverified", r["availability_groups"])
                self.assertIn("UNKNOWN", json.dumps(r, ensure_ascii=False))
            else:
                self.assertIn(r["licence"], eng.KNOWN_LICENSES)
                expected = "COMMERCIAL_ALLOWED" if r["licence"] in eng.COMMERCIAL_LICENSES else "NON_COMMERCIAL_ONLY"
                self.assertEqual(r["license_group"], expected)
                if expected == "COMMERCIAL_ALLOWED":
                    self.assertIn("commercial_use_permitted", r["availability_groups"])
                else:
                    self.assertIn("non_commercial_only", r["availability_groups"])
        self.assertEqual(sum(self.manifest["by_license_group"].values()), len(self.records))

    def test_strict_complete_validation_and_quality(self) -> None:
        for r in self.phase2_real:
            validation = r.get("complete_validation")
            checks = r.get("strict_complete_checks")
            self.assertIsInstance(validation, dict)
            self.assertIsInstance(checks, dict)
            self.assertIs(validation.get("applicable"), True)
            all_true = bool(checks) and all(bool(v) for v in checks.values() if isinstance(v, bool))
            self.assertEqual(validation.get("all_checks_passed"), all_true)
            expected = "COMPLETE_REAL_VEHICLE" if all_true else "PARTIAL_REAL_VEHICLE"
            self.assertEqual(r["global_classification"], expected)
            self.assertIn(expected, r["classifications"])
            self.assertIs(r["x_ray_ready"], False)
            self.assertIn(r["quality_grade"], {"excellent", "good", "fair", "low"})
            if not all_true:
                self.assertTrue(r["partial_reasons"])
        for r in self.phase2_records:
            if r["real_production_vehicle"] is not True:
                self.assertIn(r["global_classification"], {"GENERIC_VEHICLE", "CONCEPT_VEHICLE"})
                self.assertIs(r["complete_validation"].get("applicable"), False)

    def test_duplicate_report_and_source_health(self) -> None:
        duplicate = load(REPORTS / "global_duplicate_report.json")
        self.assertEqual(duplicate["duplicate_count"], len(self.manifest.get("duplicates", [])))
        self.assertIn("duplicates", duplicate)
        shas = [r["sha256"] for r in self.records]
        self.assertEqual(len(shas), len(set(shas)))
        entries = self.health["entries"]
        self.assertGreaterEqual(len(entries), 2)
        for entry in entries:
            self.assertIs(entry["treated_as_missing"], False)
            self.assertTrue(entry["health_status"])
            self.assertIn("rate_limit_policy", entry)
        nhtsa = next((e for e in entries if e["source_id"] == "nhtsa_vpic"), None)
        self.assertIsNotNone(nhtsa)
        if (self.manifest.get("catalog") or {}).get("nhtsa_errors"):
            self.assertTrue(nhtsa.get("http_403_observed") or nhtsa.get("errors"))

    def test_required_phase2_reports_exist(self) -> None:
        required = (
            "GLOBAL_VEHICLE_DISCOVERY_REPORT.md", "GLOBAL_VEHICLE_ACQUISITION_REPORT.md",
            "GLOBAL_VEHICLE_COVERAGE_REPORT.md", "GLOBAL_VEHICLE_MISSING_MODELS.md",
            "GLOBAL_GLB_QUALITY_REPORT.md", "GLOBAL_LICENSE_REPORT.md",
            "GLOBAL_DUPLICATE_REPORT.md", "GLOBAL_SOURCE_HEALTH_REPORT.md",
            "GLOBAL_VEHICLE_PHASE2_FINAL_REPORT.md",
        )
        for name in required:
            path = REPORTS / name
            self.assertTrue(path.is_file(), name)
            self.assertGreater(path.stat().st_size, 200, name)
        final = (REPORTS / "GLOBAL_VEHICLE_PHASE2_FINAL_REPORT.md").read_text(encoding="utf-8").lower()
        for token in ("previous real vehicles", "new real vehicles", "new glbs acquired",
                      "new brands", "new generations", "commercial-allowed", "non-commercial",
                      "unknown/unverified", "failed downloads", "rejected", "duplicates",
                      "verified glb size", "release url", "commit sha", "ci run", "remaining gaps"):
            self.assertIn(token, final)
        license_text = (REPORTS / "GLOBAL_LICENSE_REPORT.md").read_text(encoding="utf-8")
        for token in ("COMMERCIAL_ALLOWED", "NON_COMMERCIAL_ONLY", "UNKNOWN_OR_UNVERIFIED",
                      "never assumed permitted"):
            self.assertIn(token, license_text)
        self.assertTrue((REPORTS / "global_vehicle_discovery_report.json").is_file())
        self.assertTrue((REPORTS / "global_source_health_report.json").is_file())
        self.assertTrue((REPORTS / "global_duplicate_report.json").is_file())

    def test_viewer_and_garage_phase2_filters(self) -> None:
        viewer = (ROOT / "viewer" / "index.html").read_text(encoding="utf-8")
        for token in ("vBody", "vPoly", "vQuality", "vLicenseGroup", "vGeneration",
                      "vModel", "vClass", "vehicleThumbCache", "vehicleLoadStatus",
                      "Show more", "lazy"):
            self.assertIn(token, viewer)
        garage = (ROOT / "garage" / "index.html").read_text(encoding="utf-8")
        for token in ("gBrand", "gClass", "gLicenseGroup", "gPoly", "gQuality",
                      "garageVehicleStatus", "Show more", "detail.features || {}"):
            self.assertIn(token, garage)
        self.assertIs(self.index["vehicles"][0]["glb"]["x_ray_ready"], False)


class Phase2EngineTest(unittest.TestCase):
    def test_obj_to_glb_conversion(self) -> None:
        raw = b"v 0 0 0\nv 1 0 0\nv 0 1 0\nv 0 0 1\nf 1 2 3\nf 1 2 4\n"
        glb_bytes = eng.convert_obj_to_glb(raw)
        glb = base.parse_glb_bytes(glb_bytes, "test obj")
        self.assertTrue(glb.valid, glb.errors)
        self.assertEqual(glb.triangles, 2)
        self.assertEqual(eng.detect_source_format(raw, "car.obj"), "obj")

    def test_stl_to_glb_conversion_ascii_and_binary(self) -> None:
        ascii_stl = (b"solid car\nfacet normal 0 0 1\nouter loop\n"
                     b"vertex 0 0 0\nvertex 1 0 0\nvertex 0 1 0\nendloop\nendfacet\nendsolid car\n")
        glb = base.parse_glb_bytes(eng.convert_stl_to_glb(ascii_stl), "test stl ascii")
        self.assertTrue(glb.valid, glb.errors)
        self.assertEqual(glb.triangles, 1)
        payload = struct.pack("<12fH", 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0)
        binary_stl = b"\0" * 80 + struct.pack("<I", 1) + payload
        glb2 = base.parse_glb_bytes(eng.convert_stl_to_glb(binary_stl), "test stl binary")
        self.assertTrue(glb2.valid, glb2.errors)
        self.assertEqual(glb2.triangles, 1)

    def test_gltf_to_glb_embeds_data_uri_buffer(self) -> None:
        vertex_bytes = struct.pack("<fff", 0, 0, 0) + struct.pack("<fff", 1, 0, 0) + struct.pack("<fff", 0, 1, 0)
        index_bytes = struct.pack("<III", 0, 1, 2)
        combined = vertex_bytes + index_bytes
        doc = {
            "asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
            "nodes": [{"mesh": 0}],
            "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}],
            "accessors": [
                {"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3",
                 "min": [0, 0, 0], "max": [1, 1, 0]},
                {"bufferView": 1, "componentType": 5125, "count": 3, "type": "SCALAR"},
            ],
            "bufferViews": [
                {"buffer": 0, "byteOffset": 0, "byteLength": len(vertex_bytes)},
                {"buffer": 0, "byteOffset": len(vertex_bytes), "byteLength": len(index_bytes)},
            ],
            "buffers": [{"byteLength": len(combined),
                         "uri": "data:application/octet-stream;base64," + base64.b64encode(combined).decode()}],
        }
        raw = json.dumps(doc).encode("utf-8")
        glb_bytes = eng.convert_gltf_to_glb(raw, "repo", "main", "models/car.gltf",
                                            lambda url: (None, "should not fetch"))
        glb = base.parse_glb_bytes(glb_bytes, "test gltf")
        self.assertTrue(glb.valid, glb.errors)
        self.assertEqual(glb.triangles, 1)
        self.assertEqual(eng.detect_source_format(raw, "car.gltf"), "gltf")

    def test_failure_modes(self) -> None:
        with self.assertRaises(ValueError):
            eng.convert_source_to_glb(b"not a model", "car.fbx", "repo", "main", "car.fbx",
                                      lambda url: (None, "no fetch"))
        with self.assertRaises(ValueError):
            eng.convert_source_to_glb(b"just text", "car.bin", "repo", "main", "car.bin",
                                      lambda url: (None, "no fetch"))
        self.assertEqual(eng.detect_source_format(b"random bytes", "mystery.bin"), "bin")
        bad = base.parse_glb_bytes(b"not a glb", "bad")
        self.assertFalse(bad.valid)
        self.assertTrue(bad.errors)

    def test_unknown_license_group_and_availability(self) -> None:
        self.assertEqual(eng.license_group_for("CC0-1.0"), "COMMERCIAL_ALLOWED")
        self.assertEqual(eng.license_group_for("CC-BY-NC-4.0"), "NON_COMMERCIAL_ONLY")
        self.assertEqual(eng.license_group_for(None), "UNKNOWN_OR_UNVERIFIED")
        info = eng.unknown_license_info("licence not stated", "https://example.test/source")
        self.assertEqual(info["licence"], "UNKNOWN")
        self.assertIsNone(info["commercial_use_allowed"])
        self.assertEqual(eng.license_group_for(info["license_id"], info["licence"]), "UNKNOWN_OR_UNVERIFIED")
        groups = eng.availability_groups_for("UNKNOWN", info)
        self.assertIn("unknown_or_unverified", groups)
        self.assertNotIn("commercial_use_permitted", groups)

    def test_geometry_deduplication_does_not_use_filename_alone(self) -> None:
        base_record = {
            "vehicle_id": "real-test-1", "brand": "Chevrolet", "model": "Corvette ZR1",
            "year": 2025, "generation": None, "triangle_count": 10000,
            "bounding_box": {"dimensions_m": [4.5, 2.0, 1.2], "unit_guess": "meters"},
            "sha256": "a" * 64, "source_id": "src", "source_candidate_id": "cand-1",
            "original_filename": "one.glb",
        }
        same_sha = dict(base_record, vehicle_id="real-test-2", sha256="a" * 64,
                        source_candidate_id="cand-2", original_filename="two.glb")
        near_geometry = dict(base_record, vehicle_id="real-test-3", sha256="b" * 64,
                             source_candidate_id="cand-3", original_filename="three.glb")
        different_geometry = dict(base_record, vehicle_id="real-test-4", sha256="c" * 64,
                                  source_candidate_id="cand-4", original_filename="four.glb",
                                  triangle_count=15000)
        accepted, duplicates, _ = eng.deduplicate_new_records(
            [base_record], [same_sha, near_geometry, different_geometry])
        accepted_ids = {r["vehicle_id"] for r in accepted}
        self.assertNotIn("real-test-2", accepted_ids)
        self.assertNotIn("real-test-3", accepted_ids)
        self.assertIn("real-test-4", accepted_ids)
        self.assertEqual(len(duplicates), 2)
        self.assertTrue(eng.geometry_duplicate(base_record, near_geometry))


if __name__ == "__main__":
    unittest.main()
