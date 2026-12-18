"""Tests for the OBD Automotive Audio dataset (Phase 1 / 1.1).

Standard library only. Run with: python3 -m unittest tests.test_audio_dataset -v
These tests never touch the Garage workstream.
"""
from __future__ import annotations

import copy
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIO = ROOT / "OBD_AUTOMOTIVE_AUDIO"
sys.path.insert(0, str(AUDIO / "tools"))

import audio_qa  # noqa: E402
from audio_probe import probe_file  # noqa: E402

LABELS = {"confirmed_fault", "suspected_fault", "normal_operation", "synthetic_sound", "synthetic", "unknown"}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def load(name: str) -> dict:
    return json.loads((AUDIO / name).read_text(encoding="utf-8"))


class AudioDatasetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = load("MANIFEST.json")
        cls.retained = cls.manifest.get("recordings") or []
        cls.quarantined = cls.manifest.get("quarantined") or []

    def test_manifest_and_reports_exist(self) -> None:
        for name in ("MANIFEST.json", "SOURCE_LEDGER.json", "LICENSE_AUDIT.md", "AUDIO_QUALITY_REPORT.md",
                     "COVERAGE_MATRIX.md", "MISSING_DATA.md", "AUDIO_CONTENT_VERIFICATION.md",
                     "QUARANTINE_REPORT.md", "LABEL_INTEGRITY_REPORT.md"):
            self.assertTrue((AUDIO / name).is_file(), name)

    def test_every_recorded_file_exists_and_keeps_its_hash(self) -> None:
        for rec in self.retained + self.quarantined:
            path = AUDIO / str(rec.get("local_path") or "")
            self.assertTrue(path.is_file(), f"{rec.get('recording_id')}: {rec.get('local_path')}")
            probe = probe_file(path)
            self.assertTrue(probe["valid"], rec.get("recording_id"))
            self.assertEqual(probe["sha256"], rec.get("sha256"), rec.get("recording_id"))
            self.assertEqual(probe["bytes"], rec.get("bytes"), rec.get("recording_id"))

    def test_sha256_is_unique_across_retained_and_quarantined(self) -> None:
        seen: dict[str, str] = {}
        for rec in self.retained + self.quarantined:
            sha = str(rec.get("sha256"))
            self.assertRegex(sha, SHA_RE, str(rec.get("recording_id")))
            self.assertNotIn(sha, seen, f"{rec.get('recording_id')} duplicates {seen.get(sha)}")
            seen[sha] = str(rec.get("recording_id"))

    def test_metadata_completeness_and_licence_evidence(self) -> None:
        for rec in self.retained:
            rid = rec.get("recording_id")
            for key in ("source_url", "download_url", "licence", "licence_evidence", "sha256", "container",
                        "codec", "duration_s", "sample_rate_hz", "channels", "category", "sound_event",
                        "label", "label_evidence", "label_evidence_source", "verification_status", "confidence"):
                self.assertIn(key, rec, f"{rid}: missing {key}")
            self.assertTrue(str(rec.get("source_url") or "").startswith("https://"), rid)
            self.assertTrue(str(rec.get("download_url") or "").startswith("https://"), rid)
            self.assertTrue(str(rec.get("licence_evidence") or "").strip(), rid)
            self.assertNotEqual(rec.get("licence"), "Unverified", rid)

    def test_label_integrity(self) -> None:
        for rec in self.retained:
            self.assertIn(rec.get("label"), LABELS, str(rec.get("recording_id")))
            self.assertTrue(str(rec.get("label_evidence") or "").strip(), str(rec.get("recording_id")))
            self.assertIn(rec.get("confidence"), {"medium", "low"}, str(rec.get("recording_id")))
            if rec.get("label") == "confirmed_fault":
                self.assertIn("confirm", str(rec.get("label_evidence")).lower())
            self.assertIsInstance(rec.get("human_review_required"), bool)

    def test_lingua_libre_detection(self) -> None:
        example = {"source_id": "File:LL-Q7976 (mis)-Wu Xielong-Fuel-injector.wav",
                   "creator": "Speaker: Wu Xielong Recorder: Wu Xielong"}
        self.assertTrue(audio_qa.lingual_libre(example))
        self.assertFalse(audio_qa.lingual_libre({"source_id": "File:BMW M5.ogg", "creator": "FiExhaust"}))
        for rec in self.retained + self.quarantined:
            if audio_qa.lingual_libre(rec):
                self.assertIn("quarantine", str(rec.get("local_path")) if rec in self.quarantined else "")

    def test_speech_heuristic_quarantines_spoken_word(self) -> None:
        spoken = {"duration_s": 1.4, "voiced_ratio": 0.6, "syllable_rate_hz": 4.0}
        self.assertTrue(audio_qa.speech_suspected(spoken))
        engine = {"duration_s": 40.0, "voiced_ratio": 0.1, "syllable_rate_hz": 0.4}
        self.assertFalse(audio_qa.speech_suspected(engine))

    def test_nothing_is_quarantined_without_a_reason(self) -> None:
        allowed = {"lingua_libre_pronunciation", "spoken_word_suspected", "low_level_or_silent",
                   "automotive_relevance_unverified"}
        for rec in self.quarantined:
            self.assertIn(rec.get("quarantined_reason"), allowed, str(rec.get("recording_id")))
            self.assertTrue(str(rec.get("local_path")).startswith("quarantine/"), str(rec.get("local_path")))
            self.assertTrue((AUDIO / str(rec.get("local_path"))).is_file())

    def test_retained_and_quarantined_are_disjoint(self) -> None:
        retained_ids = {r["recording_id"] for r in self.retained}
        quarantined_ids = {r["recording_id"] for r in self.quarantined}
        self.assertEqual(retained_ids & quarantined_ids, set())
        self.assertEqual(self.manifest["counts"]["recordings_listed"], len(self.retained))
        self.assertEqual(self.manifest["counts"].get("quarantined", 0), len(self.quarantined))


if __name__ == "__main__":
    unittest.main()
