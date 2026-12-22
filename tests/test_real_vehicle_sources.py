"""Automated validation tests for the Real Automotive GLB source registry (Milestone 1).

Runs offline against the committed registry and generated deliverables; it never
downloads a 3D asset and never mutates the repository.
"""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "07_TOOLS_AND_CONVERSION" / "Real_Vehicles"
DATA = BASE / "data"
VALIDATOR = BASE / "validate_real_registry.py"
REGISTRY = BASE / "source_registry.json"
UNKNOWN_STATUSES = {
    "per_model_declared_unverified", "account_gated_unverified", "marketplace_per_model_unverified",
    "per_dataset_licence_tag_unverified", "not_stated_in_readme", "not_stated", "unverified",
}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class RealVehicleRegistryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.registry = load(REGISTRY)
        cls.discovery = load(DATA / "source_discovery.json")
        cls.licensing = load(DATA / "licensing_matrix.json")
        cls.vehicles = load(DATA / "vehicle_coverage_matrix.json")
        cls.internal = load(DATA / "internal_component_coverage.json")
        cls.shortlist = load(DATA / "acquisition_shortlist.json")
        cls.missing = load(DATA / "missing_coverage_report.json")
        cls.candidates = load(DATA / "candidates.json")
        cls.manifest = load(DATA / "manifest.json")

    def test_registry_validator_passes_without_modifying_files(self) -> None:
        result = subprocess.run([sys.executable, str(VALIDATOR)], cwd=ROOT,
                                capture_output=True, text=True, timeout=120, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + "\n" + result.stderr)
        self.assertIn("PASSED", result.stdout)
        report = load(DATA / "validation_report.json")
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["errors"], [])
        self.assertGreater(report["checks_passed"], 200)

    def test_registry_has_public_urls_queries_and_licence_evidence(self) -> None:
        self.assertEqual(self.registry["phase"], "real_automotive_glb_master_collection")
        self.assertEqual(self.registry["milestone"], "1")
        self.assertGreaterEqual(len(self.registry["sources"]), 20)
        ids = [s["source_id"] for s in self.registry["sources"]]
        self.assertEqual(len(ids), len(set(ids)))
        for s in self.registry["sources"]:
            self.assertTrue(s["url"].startswith("https://"), s["source_id"])
            self.assertTrue(str(s["licence_evidence"]).strip(), s["source_id"])
            self.assertEqual(s["evidence_date"], "2026-12-21")
            self.assertTrue(str(s["notes"]).strip(), s["source_id"])
            if s.get("licence_url") is not None:
                self.assertTrue(str(s["licence_url"]).startswith("https://"), s["source_id"])
        queries = self.registry["discovery_queries"]
        for key in ("github_repositories", "huggingface_datasets", "wikimedia_commons", "oem_press_pages"):
            self.assertTrue(queries[key], key)

    def test_unknown_licensing_is_never_permitted(self) -> None:
        for s in self.licensing["sources"]:
            if s["licence_status"] in UNKNOWN_STATUSES or not s.get("licence"):
                self.assertIsNone(s["commercial_use_allowed"], s["source_id"])
                self.assertIsNone(s["redistribution_allowed"], s["source_id"])
        for c in self.candidates["candidates"]:
            if c["licence_status"] in UNKNOWN_STATUSES or not c.get("licence"):
                self.assertIsNone(c["commercial_use_allowed"], c["candidate_id"])
                self.assertIsNone(c["redistribution_allowed"], c["candidate_id"])

    def test_every_candidate_is_discovered_only_and_never_verified(self) -> None:
        self.assertGreater(len(self.candidates["candidates"]), 0)
        for c in self.candidates["candidates"]:
            self.assertEqual(c["acquisition_status"], "discovered_only_not_downloaded")
            self.assertFalse(c["downloaded"])
            self.assertFalse(c["model_verified"])
            self.assertIsNot(c["real_production_vehicle"], True)
            self.assertFalse(c.get("x_ray_ready", False))
            self.assertTrue(str(c["licence_evidence"]).strip())
        self.assertEqual(self.manifest["counts"]["real_complete_vehicles_acquired"], 0)
        self.assertEqual(self.manifest["counts"]["real_x_ray_ready_vehicles"], 0)

    def test_vehicle_coverage_covers_every_project_vehicle_and_gaps(self) -> None:
        expected = {v["coverage_id"] for v in self.vehicles["vehicles"]}
        self.assertGreaterEqual(len(expected), 800)
        self.assertEqual(set(self.missing["vehicles_without_real_model"]), expected)
        self.assertEqual(self.vehicles["counts"]["vehicles"], len(expected))
        for v in self.vehicles["vehicles"]:
            self.assertFalse(v["real_model_found"])
            self.assertFalse(v["x_ray_ready"])
            self.assertEqual(v["licence_status"], "not_acquired_no_model")
            self.assertIn(v["real_model_status"],
                          {"not_found_in_checked_sources", "unverified_candidate_only"})

    def test_internal_component_matrix_lists_every_missing_group(self) -> None:
        groups = self.registry["component_groups"]
        self.assertEqual(len(groups), 12)
        self.assertEqual(self.internal["component_groups"], groups)
        self.assertEqual(len(self.internal["vehicles"]), len(self.vehicles["vehicles"]))
        for row in self.internal["vehicles"]:
            self.assertEqual(row["present_groups"], [])
            self.assertEqual(row["missing_groups"], groups)
            self.assertFalse(row["x_ray_ready"])
        self.assertEqual(self.internal["counts"]["fully_covered_vehicles"], 0)

    def test_shortlist_is_concept_and_generic_only_until_a_real_file_is_verified(self) -> None:
        self.assertEqual(self.shortlist["real_vehicle_acquisition_ready"], [])
        self.assertTrue(self.shortlist["counts"]["sources_acquisition_ready"] >= 4)
        self.assertEqual(self.shortlist["counts"]["shortlisted_candidates"],
                         len(self.shortlist["candidates"]))
        self.assertGreaterEqual(self.shortlist["counts"]["shortlisted_candidates"], 1)
        discovery_ids = {c["candidate_id"] for c in self.candidates["candidates"]}
        for c in self.shortlist["candidates"]:
            self.assertIsNot(c["real_production_vehicle"], True)
            self.assertIn(c["candidate_id"], discovery_ids)
            self.assertTrue(str(c["requires_before_acquisition"]).strip())
        for s in self.shortlist["sources"]:
            if s["acquisition_ready"]:
                self.assertIsNotNone(s["commercial_use_allowed"], s["source_id"])
                self.assertIsNotNone(s["redistribution_allowed"], s["source_id"])

    def test_missing_coverage_and_manifest_keep_phase_open(self) -> None:
        self.assertFalse(self.missing["phase_complete"])
        self.assertFalse(self.manifest["phase_complete"])
        self.assertEqual(self.manifest["milestone_1_status"], "complete_after_validation")
        self.assertEqual(len(self.missing["missing_part_groups"]), 12)
        self.assertTrue(str(self.missing["gate_reason"]).strip())
        self.assertEqual(self.missing["counts"]["vehicles_without_real_model"],
                         len(self.vehicles["vehicles"]))
        self.assertGreater(self.manifest["counts"]["duplicates_detected"], 0)
        self.assertGreater(self.manifest["counts"]["candidates_misleading_generic"], 0)
        for rel in self.manifest["deliverables"].values():
            self.assertTrue((ROOT / rel).is_file(), rel)

    def test_discovery_covers_every_registered_source_and_records_checks(self) -> None:
        reg_ids = {s["source_id"] for s in self.registry["sources"]}
        src_ids = {s["source_id"] for s in self.discovery["sources"]}
        self.assertEqual(reg_ids, src_ids)
        for s in self.discovery["sources"]:
            self.assertIsInstance(s.get("discovery_check"), dict)
        for key in ("github_search", "huggingface", "wikimedia_commons", "oem_press_pages"):
            self.assertIn(key, self.discovery["dynamic_queries"])
        self.assertEqual(self.discovery["source_ranking"][0].get("rank"), 1)
        self.assertTrue(all("weighted_score" in r for r in self.discovery["source_ranking"]))


if __name__ == "__main__":
    unittest.main()
