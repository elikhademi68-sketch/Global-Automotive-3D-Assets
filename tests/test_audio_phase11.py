"""Tests for OBD Automotive Audio Phase 1 / 1.1 (acquisition, screen, quarantine).

Standard library only. Run with: python3 -m unittest tests.test_audio_phase11 -v
"""
from __future__ import annotations

import io
import json
import re
import sys
import unittest
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIO = ROOT / "OBD_AUTOMOTIVE_AUDIO"
sys.path.insert(0, str(AUDIO / "tools"))

import audio_acquire  # noqa: E402
import audio_qa  # noqa: E402
from audio_probe import probe_file  # noqa: E402

LABELS = {"confirmed_fault", "suspected_fault", "normal_operation", "synthetic_sound", "synthetic", "unknown"}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def load(name: str) -> dict:
    return json.loads((AUDIO / name).read_text(encoding="utf-8"))


class AudioManifestTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = load("MANIFEST.json")
        cls.retained = cls.manifest.get("recordings") or []
        cls.quarantined = cls.manifest.get("quarantined") or []
        # The QA screen adds the quarantine section and the QA reports; on a tree
        # where it has not run yet (Phase 1 manifest only) those checks skip.
        cls.qa_ran = "quarantined" in cls.manifest

    def test_reports_exist(self) -> None:
        if not self.qa_ran:
            self.skipTest("QA screen has not run on this tree")
        for name in ("MANIFEST.json", "SOURCE_LEDGER.json", "LICENSE_AUDIT.md", "AUDIO_QUALITY_REPORT.md",
                     "COVERAGE_MATRIX.md", "MISSING_DATA.md", "AUDIO_CONTENT_VERIFICATION.md",
                     "QUARANTINE_REPORT.md", "LABEL_INTEGRITY_REPORT.md", "AUDIO_DATASET_REPORT.md"):
            self.assertTrue((AUDIO / name).is_file(), name)

    def test_stored_files_preserve_their_sha256_and_bytes(self) -> None:
        for rec in self.retained + self.quarantined:
            path = AUDIO / str(rec.get("local_path") or "")
            self.assertTrue(path.is_file(), f"{rec.get('recording_id')}: {rec.get('local_path')}")
            probe = probe_file(path)
            self.assertTrue(probe["valid"], str(rec.get("recording_id")))
            self.assertEqual(probe["sha256"], rec.get("sha256"), str(rec.get("recording_id")))
            self.assertEqual(probe["bytes"], rec.get("bytes"), str(rec.get("recording_id")))

    def test_sha256_unique_and_well_formed(self) -> None:
        seen: dict[str, str] = {}
        for rec in self.retained + self.quarantined:
            sha = str(rec.get("sha256"))
            self.assertRegex(sha, SHA_RE, str(rec.get("recording_id")))
            self.assertNotIn(sha, seen, f"{rec.get('recording_id')} duplicates {seen.get(sha)}")
            seen[sha] = str(rec.get("recording_id"))

    def test_licence_evidence_on_every_retained_recording(self) -> None:
        for rec in self.retained:
            rid = str(rec.get("recording_id"))
            if rid.startswith("legacy_"):
                self.assertEqual(rec.get("licence"), "Unverified", rid)
                continue
            self.assertTrue(str(rec.get("source_url") or "").startswith("https://"), rid)
            self.assertTrue(str(rec.get("download_url") or "").startswith("https://"), rid)
            self.assertTrue(str(rec.get("licence") or "").strip(), rid)
            self.assertTrue(str(rec.get("licence_evidence") or "").strip(), rid)
            self.assertNotEqual(rec.get("licence"), "Unverified", rid)

    def test_label_integrity(self) -> None:
        if not self.qa_ran:
            self.skipTest("QA screen has not run on this tree")
        for rec in self.retained:
            rid = str(rec.get("recording_id"))
            self.assertIn(rec.get("label"), LABELS, rid)
            self.assertTrue(str(rec.get("label_evidence") or "").strip(), rid)
            self.assertIn(rec.get("verification_status"), {"audio_content_screened", "content_not_screened"}, rid)
            if rec.get("label") == "confirmed_fault":
                self.assertIn("confirm", str(rec.get("label_evidence")).lower(), rid)
            if rec.get("label") in {"unknown", "suspected_fault"}:
                self.assertTrue(rec.get("human_review_required"), rid)

    def test_quarantine_entries_keep_bytes_and_reason(self) -> None:
        allowed = {"lingua_libre_pronunciation", "spoken_word_suspected", "low_level_or_silent",
                   "automotive_relevance_unverified"}
        for rec in self.quarantined:
            rid = str(rec.get("recording_id"))
            self.assertIn(rec.get("quarantined_reason"), allowed, rid)
            self.assertTrue(str(rec.get("local_path")).startswith("quarantine/"), rid)
            self.assertTrue((AUDIO / str(rec["local_path"])).is_file(), rid)

    def test_retained_and_quarantined_are_disjoint_and_counted(self) -> None:
        ids_r = {r["recording_id"] for r in self.retained}
        ids_q = {r["recording_id"] for r in self.quarantined}
        self.assertEqual(ids_r & ids_q, set())
        self.assertEqual(self.manifest["counts"]["recordings_listed"], len(self.retained))


class AudioScreenTest(unittest.TestCase):
    def test_lingua_libre_detection(self) -> None:
        self.assertTrue(audio_qa.lingual_libre({"source_id": "File:LL-Q7976 (mis)-Wu Xielong-Fuel-injector.wav"}))
        self.assertTrue(audio_qa.lingual_libre({"creator": "Speaker: A Recorder: B"}))
        self.assertFalse(audio_qa.lingual_libre({"source_id": "File:BMW M5.ogg", "creator": "FiExhaust"}))

    def test_speech_heuristic(self) -> None:
        self.assertTrue(audio_qa.speech_suspected({"duration_s": 1.4, "voiced_ratio": 0.6, "syllable_rate_hz": 4.0}))
        self.assertFalse(audio_qa.speech_suspected({"duration_s": 40.0, "voiced_ratio": 0.1, "syllable_rate_hz": 0.4}))

    def test_no_promotion_of_suspected_to_confirmed(self) -> None:
        for rec in load("MANIFEST.json").get("recordings") or []:
            if rec.get("label") == "confirmed_fault":
                self.assertIn("confirm", str(rec.get("label_evidence") or "").lower())


class AudioRetryTest(unittest.TestCase):
    def test_http_429_retried_with_retry_after(self) -> None:
        calls: list[str] = []

        class FakeResp:
            status = 200
            headers: dict = {}

            def read(self, _n: int = -1) -> bytes:
                return b"ok"

            def __enter__(self):
                return self

            def __exit__(self, *_a):
                return False

        def fake_urlopen(request, timeout=0):
            calls.append(request.full_url)
            if len(calls) == 1:
                raise urllib.error.HTTPError(request.full_url, 429, "Too Many", {"Retry-After": "0"}, io.BytesIO(b""))
            return FakeResp()

        orig_open, orig_sleep = audio_acquire.urllib.request.urlopen, audio_acquire.time.sleep
        audio_acquire.urllib.request.urlopen = fake_urlopen
        audio_acquire.time.sleep = lambda _s: None
        try:
            status, _h, body = audio_acquire.fetch("https://example.org/x", timeout=5)
        finally:
            audio_acquire.urllib.request.urlopen = orig_open
            audio_acquire.time.sleep = orig_sleep
        self.assertEqual(status, 200)
        self.assertEqual(body, b"ok")
        self.assertEqual(len(calls), 2)
        self.assertTrue(any(e.get("status") == 429 for e in audio_acquire.RETRY_EVENTS))

    def test_exhausted_retries_bounded(self) -> None:
        calls: list[str] = []

        def fake_urlopen(request, timeout=0):
            calls.append(request.full_url)
            raise urllib.error.HTTPError(request.full_url, 429, "Too Many", {}, io.BytesIO(b""))

        orig_open, orig_sleep = audio_acquire.urllib.request.urlopen, audio_acquire.time.sleep
        audio_acquire.urllib.request.urlopen = fake_urlopen
        audio_acquire.time.sleep = lambda _s: None
        try:
            status, _h, body = audio_acquire.fetch("https://example.org/y", timeout=5)
        finally:
            audio_acquire.urllib.request.urlopen = orig_open
            audio_acquire.time.sleep = orig_sleep
        self.assertEqual(status, 429)
        self.assertEqual(body, b"")
        self.assertEqual(len(calls), 5)


if __name__ == "__main__":
    unittest.main()
