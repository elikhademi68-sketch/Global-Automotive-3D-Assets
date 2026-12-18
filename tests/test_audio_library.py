"""Tests for the expanded OBD automotive audio library (manifest, taxonomy, validation)."""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIO_TOOLS = ROOT / "07_TOOLS_AND_CONVERSION" / "Audio"
AUDIO_ROOT = ROOT / "OBD_AUTOMOTIVE_AUDIO"
sys.path.insert(0, str(AUDIO_TOOLS))

import audio_common as common  # noqa: E402


class AudioTaxonomyTests(unittest.TestCase):
    def test_taxonomy_has_all_sixteen_categories_and_unique_ids(self):
        taxonomy = common.load_json(AUDIO_ROOT / "manifests" / "taxonomy.json")
        folders = [category["folder"] for category in taxonomy.get("categories", [])]
        self.assertEqual(len(folders), 16)
        self.assertTrue(all(folder[:2].isdigit() for folder in folders))
        ids = [entry["id"] for entry in common.taxonomy_sounds()]
        self.assertGreaterEqual(len(ids), 150)
        self.assertEqual(len(ids), len(set(ids)))
        for entry in common.taxonomy_sounds():
            self.assertTrue(entry.get("queries"))
            self.assertIn(entry.get("kind"), {"normal", "fault", "unknown"})
            if entry.get("kind") == "fault":
                self.assertTrue(entry.get("fault_type"))

    def test_every_category_folder_exists_with_readme(self):
        taxonomy = common.load_json(AUDIO_ROOT / "manifests" / "taxonomy.json")
        for category in taxonomy["categories"]:
            folder = AUDIO_ROOT / category["folder"]
            self.assertTrue(folder.is_dir(), folder)
            self.assertTrue((folder / "README.md").is_file(), folder)
        for generated in ("17_PROCESSED_AUDIO", "18_WAVEFORMS", "19_SPECTROGRAMS", "manifests", "reports"):
            self.assertTrue((AUDIO_ROOT / generated / "README.md").is_file() or (AUDIO_ROOT / generated).is_dir())


class AudioManifestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets = common.manifest_assets()
        cls.taxonomy = common.taxonomy_by_id()

    def test_manifest_contains_seed_and_phase1_recordings(self):
        self.assertGreaterEqual(len(self.assets), 53)
        self.assertEqual(len({asset["asset_id"] for asset in self.assets}), len(self.assets))
        phase1 = common.phase1_assets()
        self.assertEqual(len(phase1), 11)

    def test_required_metadata_keys_exist_on_every_record(self):
        for asset in self.assets:
            for field in common.REQUIRED_METADATA_FIELDS:
                self.assertIn(field, asset, f"{asset.get('asset_id')} missing {field}")

    def test_fault_labels_are_conservative(self):
        confirmations = common.load_json(common.CONFIRMATIONS_PATH, {}) or {}
        for asset in self.assets:
            classification = asset.get("classification")
            if classification == "confirmed_fault":
                self.assertIn(asset["asset_id"], confirmations)
            if classification in ("suspected_fault", "confirmed_fault"):
                self.assertTrue(asset.get("fault_type"))
                self.assertTrue(asset.get("label_evidence"))
            else:
                self.assertIsNone(asset.get("fault_type"))
            if asset.get("taxonomy_sound_id"):
                entry = self.taxonomy[asset["taxonomy_sound_id"]]
                self.assertEqual(asset["category_folder"], entry["folder"])
                self.assertEqual(asset["component"], entry["component"])

    def test_hash_and_file_integrity(self):
        seen_hashes = set()
        verified = 0
        pending = 0
        for asset in self.assets:
            path = ROOT / asset["file_path"]
            self.assertTrue(path.is_file(), asset["file_path"])
            self.assertGreater(path.stat().st_size, 128)
            self.assertEqual(path.stat().st_size, asset["file_size"])
            self.assertTrue(common.license_is_commercial(asset["license"]), asset["asset_id"])
            if common.license_requires_attribution(asset["license"]):
                self.assertTrue(asset.get("attribution"), asset["asset_id"])
            if asset.get("sha256"):
                verified += 1
                digest = common.sha256_file(path)
                self.assertEqual(digest, asset["sha256"], asset["asset_id"])
                self.assertNotIn(digest, seen_hashes)
                seen_hashes.add(digest)
            else:
                pending += 1
            with path.open("rb") as handle:
                detected = common.detect_audio_format(handle.read(64), path.name)
            self.assertEqual(detected, asset["audio_format"], asset["asset_id"])
        self.assertEqual(verified + pending, len(self.assets))
        self.assertGreaterEqual(verified, 27)

    def test_phase1_pronunciation_recordings_stay_unknown(self):
        by_id = {asset["asset_id"]: asset for asset in self.assets}
        fuel = by_id["aud_p1_wm_fuel_injector"]
        bearing = by_id["aud_p1_wm_wheel_bearing"]
        self.assertEqual(fuel["classification"], "unknown")
        self.assertEqual(bearing["classification"], "unknown")
        self.assertIsNone(bearing["fault_type"])
        self.assertIn("Lingua Libre", fuel["label_evidence"])

    def test_taxonomy_folders_and_conditions_map_to_paths(self):
        entry = self.taxonomy["brake_squealing"]
        folder = common.audio_folder_for(entry)
        self.assertEqual(folder.name, "Suspected_Fault")
        self.assertEqual(folder.parent.name, "Brake_Pad_Fault")
        self.assertEqual(folder.parent.parent.name, "06_BRAKES")
        classification, fault_type, confidence = common.classification_for_entry(entry)
        self.assertEqual(classification, "suspected_fault")
        self.assertEqual(fault_type, "brake_squeal")
        self.assertEqual(confidence, "low")


class AudioHelperTests(unittest.TestCase):
    def test_license_normalisation_and_policy(self):
        self.assertEqual(common.normalize_license("by", "https://creativecommons.org/licenses/by/4.0/"), "CC-BY-4.0")
        self.assertEqual(common.normalize_license("CC BY-SA 3.0"), "CC-BY-SA-3.0")
        self.assertEqual(common.normalize_license("CC BY-NC 4.0"), "CC-BY-NC-4.0")
        self.assertEqual(common.normalize_license("https://creativecommons.org/publicdomain/zero/1.0/"), "CC0-1.0")
        self.assertEqual(common.normalize_license("RemArc licence"), "Licence-RemArc-BBC")
        self.assertTrue(common.license_is_commercial("CC-BY-SA-4.0"))
        self.assertFalse(common.license_is_commercial("CC-BY-NC-4.0"))
        self.assertTrue(common.license_requires_attribution("CC-BY-4.0"))
        self.assertFalse(common.license_requires_attribution("CC0-1.0"))

    def test_format_detection_and_mp3_header(self):
        self.assertEqual(common.detect_audio_format(b"RIFF\x00\x00\x00\x00WAVEfmt ", "x"), "wav")
        self.assertEqual(common.detect_audio_format(b"fLaC" + b"\x00" * 16, "x"), "flac")
        self.assertEqual(common.detect_audio_format(b"OggS" + b"\x00" * 16, "x"), "ogg")
        # MPEG1 Layer III, 128 kbps, 44100 Hz, stereo.
        frame = bytes([0xFF, 0xFB, 0x90, 0x00]) + b"\x00" * 32
        self.assertEqual(common.detect_audio_format(frame, "x"), "mp3")
        info = common.mp3_header_info(frame)
        self.assertEqual(info["sample_rate"], 44100)
        self.assertEqual(info["bitrate_kbps"], 128)
        self.assertEqual(info["channels"], 2)

    def test_slug_and_id_helpers(self):
        self.assertEqual(common.slugify("Car Engine, Exterior, A.wav"), "car-engine-exterior-a")
        self.assertEqual(common.slugify("///"), "recording")
        self.assertEqual(common.make_asset_id("freesound", "345558"), "aud_fs_345558")
        self.assertTrue(common.make_asset_id("internet_archive", "item/name", "abcd").startswith("aud_ia_"))

    def test_workflow_runs_the_expanded_pipeline(self):
        workflow = (ROOT / ".github" / "workflows" / "audio_acquire.yml").read_text(encoding="utf-8")
        for script in ("discover_sounds.py", "acquire_sounds.py", "build_audio_reports.py", "validate_audio_repo.py"):
            self.assertIn(script, workflow)


class AudioValidationTests(unittest.TestCase):
    def test_validate_audio_repo_passes_with_unverified_hash_allowed(self):
        result = subprocess.run(
            [sys.executable, str(AUDIO_TOOLS / "validate_audio_repo.py"),
             "--allow-unverified-hash", "--require-reports"],
            cwd=ROOT, capture_output=True, text=True, timeout=120, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        summary = json.loads(result.stdout)
        self.assertGreaterEqual(summary["asset_count"], 53)
        self.assertEqual(summary["error_count"], 0)


if __name__ == "__main__":
    unittest.main()
