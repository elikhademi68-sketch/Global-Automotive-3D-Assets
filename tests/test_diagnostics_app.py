"""Tests for the read-only OBD diagnostics app (roadmap Step 1 data wiring).

The page at OBD_DIAGNOSTICS_PREP/app/index.html reads the preparation JSON
read-only. These tests check the front-to-back bindings and run the dedicated
validator (standard library only) so a broken path, missing label or evidence
rule regression fails CI.
"""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP_DIR = ROOT / "OBD_DIAGNOSTICS_PREP" / "app"
APP_HTML = APP_DIR / "index.html"
VALIDATOR = ROOT / "OBD_DIAGNOSTICS_PREP" / "tools" / "validate_app.py"
BOUND_FILES = [
    "OBD_DIAGNOSTICS_PREP/data/workstream_d/iran_vehicle_coverage.json",
    "OBD_DIAGNOSTICS_PREP/data/phase2/compatibility_evidence_matrix.json",
    "OBD_DIAGNOSTICS_PREP/data/workstream_b/dtc_knowledge_base_phase2.json",
    "OBD_DIAGNOSTICS_PREP/data/workstream_a/asset_index.json",
    "OBD_DIAGNOSTICS_PREP/data/phase2/dtc_coverage_report.json",
    "OBD_DIAGNOSTICS_PREP/data/phase2/asset_intelligence_audit.json",
    "OBD_DIAGNOSTICS_PREP/data/phase2/dtc_relationships.json",
    "OBD_DIAGNOSTICS_PREP/data/workstream_c/screen_specs.json",
    "OBD_DIAGNOSTICS_PREP/data/workstream_b/verification_model.json",
    "ASSET_INDEX.json",
]


class DiagnosticsAppTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.html = APP_HTML.read_text(encoding="utf-8")

    def test_the_app_page_and_every_bound_backend_file_exist(self) -> None:
        self.assertTrue(APP_HTML.is_file())
        for rel in BOUND_FILES:
            self.assertTrue((ROOT / rel).is_file(), f"missing bound data file {rel}")
            self.assertIn(rel.split("/")[-1], self.html, f"the app does not reference {rel}")

    def test_the_app_is_read_only_step_one(self) -> None:
        for token in ("navigator.serial", "navigator.bluetooth", "requestPort(", "getUserMedia", "<script src="):
            self.assertNotIn(token, self.html, f"Step 1 app should not contain {token}")
        self.assertIn("Step 1", self.html)
        self.assertIn("no adapter connected", self.html.lower())

    def test_the_evidence_labels_are_present(self) -> None:
        for label in (
            "Possible cause — not confirmed",
            "No vehicle-verified findings recorded.",
            "Selected by user — not verified by VIN",
            "No generic explanation is recorded for this code",
            "Visual reference only — not a fitment or wiring claim",
            "Discovered only — not downloaded",
            "This report records what was read",
            "confirmed_fault: null",
            "VIN decoder not configured",
        ):
            self.assertIn(label, self.html, f"missing evidence label {label!r}")

    def test_the_app_reads_preview_images_from_the_repository_main(self) -> None:
        self.assertIn(
            "https://raw.githubusercontent.com/elikhademi68-sketch/Global-Automotive-3D-Assets/main/",
            self.html,
        )
        self.assertIn("return RAW_BASE + String(path)", self.html)

    def test_the_published_site_build_outputs_a_slim_under_100_mb_dist(self) -> None:
        package = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
        self.assertIn("build", package.get("scripts", {}), "package.json has no build script")
        self.assertIn("scripts/build-site.js", package["scripts"]["build"])
        self.assertNotIn("dependencies", package, "the site build needs no npm dependencies")
        build = (ROOT / "scripts" / "build-site.js").read_text(encoding="utf-8")
        for marker in (
            "MAX_MB = 100", "dist/", "OBD_DIAGNOSTICS_PREP/app/index.html",
            "OBD_DIAGNOSTICS_PREP/ux/diagnostic_flow_wireframes.html",
            "viewer/index.html", "garage/index.html", "endsWith('.json')",
            "process.exit(1)",
        ):
            self.assertIn(marker, build, f"site build script is missing {marker!r}")
        gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("dist/", gitignore, "dist/ must stay out of git")
        self.assertFalse((ROOT / "Dockerfile").exists(), "a site with a build step must not add a Dockerfile")

    def test_the_app_validator_passes(self) -> None:
        result = subprocess.run(
            [sys.executable, str(VALIDATOR)], cwd=ROOT, capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0, result.stdout + "\n" + result.stderr)
        self.assertIn("PASSED", result.stdout)


if __name__ == "__main__":
    unittest.main()
