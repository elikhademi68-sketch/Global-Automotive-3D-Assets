"""Release-asset acquisition tests (Phase 5.2, Workstream A).

The downloads are exercised against a local HTTP server that speaks Range, so no
test needs the network, and the fixture GLB is a real minimal GLB that the
repository's own parser accepts.
"""
from __future__ import annotations

import hashlib
import http.server
import json
import struct
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACQ = ROOT / "07_TOOLS_AND_CONVERSION" / "Acquisition"
sys.path.insert(0, str(ACQ))
sys.path.insert(0, str(ROOT / "07_TOOLS_AND_CONVERSION" / "GLB_Optimization"))
import fetch_release_assets as release  # noqa: E402
from glb_parser import parse_glb_bytes  # noqa: E402


def minimal_glb(name: str = "Body") -> bytes:
    doc = {
        "asset": {"version": "2.0", "generator": "global-automotive-tests"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": name, "mesh": 0}],
        "meshes": [{"name": name, "primitives": [{"attributes": {"POSITION": 0}}]}],
        "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3",
                       "min": [0.0, 0.0, 0.0], "max": [1.0, 1.0, 1.0]}],
        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": 36}],
        "buffers": [{"byteLength": 36}],
    }
    body = json.dumps(doc).encode("utf-8")
    body += b" " * ((4 - len(body) % 4) % 4)
    binary = b"\x00" * 36
    total = 12 + 8 + len(body) + 8 + len(binary)
    return (struct.pack("<4sII", b"glTF", 2, total)
            + struct.pack("<II", len(body), 0x4E4F534A) + body
            + struct.pack("<II", len(binary), 0x004E4942) + binary)


class FakeServer:
    """A local HTTP server with Range support, a request counter and scripted faults."""

    def __init__(self, files: dict[str, bytes]) -> None:
        self.files = files
        self.requests: list[dict] = []
        self.fail_first = 0
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802 - http.server API
                name = self.path.lstrip("/")
                outer.requests.append({"path": name, "range": self.headers.get("Range")})
                if outer.fail_first > 0:
                    outer.fail_first -= 1
                    self.send_error(503)
                    return
                if name not in outer.files:
                    self.send_error(404)
                    return
                data = outer.files[name]
                header = self.headers.get("Range")
                if header and header.startswith("bytes="):
                    start = int(header[6:].split("-")[0] or 0)
                    body = data[start:]
                    self.send_response(206)
                    self.send_header("Content-Range", f"bytes {start}-{len(data) - 1}/{len(data)}")
                else:
                    body = data
                    self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args) -> None:  # keep the test output clean
                return

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    @property
    def base(self) -> str:
        host, port = self.server.server_address[:2]
        return f"http://{host}:{port}"

    def __enter__(self) -> "FakeServer":
        self.thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self.server.shutdown()
        self.server.server_close()


class ReleaseInventoryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.index = json.loads((ROOT / "ASSET_INDEX.json").read_text(encoding="utf-8"))
        cls.inventory_doc = release.load_json(release.INVENTORY_PATH) or {}
        cls.state = release.load_json(release.STATE_PATH) or {}

    def test_the_inventory_file_exists_and_covers_every_release_asset(self) -> None:
        self.assertTrue(release.INVENTORY_PATH.is_file(), "data/acquisition/release_inventory.json is missing")
        expected = {str(a.get("asset_id")) for a in self.index["assets"]
                    if a.get("storage") == "github_release" or a.get("download_status") == "external_storage"}
        listed = {str(r.get("asset_id")) for r in self.inventory_doc.get("records") or []}
        self.assertEqual(listed, expected)
        self.assertEqual(self.inventory_doc["counts"]["release_assets"], len(expected))

    def test_every_release_asset_has_a_usable_url_and_recorded_hash(self) -> None:
        for record in self.inventory_doc.get("records") or []:
            self.assertTrue(record.get("url_ok"), f"{record.get('asset_id')}: {record.get('url_problem')}")
            url = str(record.get("asset_url") or "")
            self.assertTrue(url.startswith("https://"), record.get("asset_id"))
            host = url.split("/")[2]
            self.assertIn(host, release.APPROVED_HOSTS, record.get("asset_id"))
            self.assertTrue(str(record.get("expected_sha256") or ""), record.get("asset_id"))
            self.assertGreater(int(record.get("expected_size_bytes") or 0), 0, record.get("asset_id"))
            self.assertIsInstance(record.get("license_type"), str, record.get("asset_id"))
            self.assertIn("source_url", record, record.get("asset_id"))

    def test_the_inventory_listing_matches_the_index_file_size_and_sha(self) -> None:
        by_id = {str(a.get("asset_id")): a for a in self.index["assets"]}
        for record in self.inventory_doc.get("records") or []:
            asset = by_id[str(record["asset_id"])]
            self.assertEqual(record["expected_sha256"], asset.get("sha256"))
            self.assertEqual(record["expected_size_bytes"], asset.get("file_size_bytes"))

    def test_the_state_file_is_well_formed_and_covers_every_release_asset(self) -> None:
        self.assertTrue(release.STATE_PATH.is_file(), "data/acquisition/release_downloads.json is missing")
        listed = {str(a.get("asset_id")) for a in self.inventory_doc.get("records") or []}
        self.assertEqual(set(self.state.get("assets") or {}), listed)
        counts = self.state.get("counts") or {}
        self.assertEqual(counts.get("release_assets"), len(listed))
        self.assertEqual(counts.get("verified", 0) + counts.get("pending", 0) + counts.get("failed", 0), len(listed))
        for asset_id, record in (self.state.get("assets") or {}).items():
            self.assertIn(record.get("status"), release.STATE_STATUSES, asset_id)

    def test_no_asset_is_verified_without_a_hash_and_a_glb_record(self) -> None:
        for asset_id, record in (self.state.get("assets") or {}).items():
            if record.get("status") != "verified":
                continue
            self.assertEqual(len(str(record.get("verified_sha256") or "")), 64, asset_id)
            self.assertEqual(record["verified_sha256"], record["expected_sha256"], asset_id)
            glb = record.get("glb") or {}
            self.assertIs(glb.get("valid"), True, asset_id)
            self.assertGreater(int(glb.get("nodes") or 0), 0, asset_id)

    def test_the_reports_exist_and_name_the_counts(self) -> None:
        for name in ("ACQUISITION_REPORT.md", "REMAINING_DOWNLOADS.md"):
            path = ROOT / "reports" / "phase5_2" / name
            self.assertTrue(path.is_file(), f"reports/phase5_2/{name} is missing")
            text = path.read_text(encoding="utf-8")
            self.assertIn(str(self.inventory_doc["counts"]["release_assets"]), text, name)

    def test_a_url_without_https_or_on_an_unknown_host_is_rejected(self) -> None:
        self.assertTrue(release.check_url("https://github.com/o/r/releases/download/t/a.glb")[0])
        self.assertFalse(release.check_url("http://github.com/o/r/a.glb")[0])
        self.assertFalse(release.check_url("https://example.invalid/a.glb")[0])
        self.assertFalse(release.check_url("")[0])


class ReleaseDownloadTest(unittest.TestCase):
    def test_a_verified_download_checks_size_sha256_and_the_glb(self) -> None:
        data = minimal_glb()
        sha = hashlib.sha256(data).hexdigest()
        with FakeServer({"a.glb": data}) as server, tempfile.TemporaryDirectory() as tmp:
            result = release.download_one(f"{server.base}/a.glb", Path(tmp) / "a.glb",
                                          expected_sha256=sha, expected_size=len(data))
            self.assertEqual(result["status"], "verified", result.get("error"))
            self.assertEqual(result["verified_sha256"], sha)
            self.assertEqual(result["glb"]["nodes"], 1)
            self.assertEqual(result["glb"]["triangles"], 1)

    def test_a_checksum_mismatch_is_detected_and_retried_from_scratch(self) -> None:
        data = minimal_glb()
        wrong = "0" * 64
        with FakeServer({"a.glb": data}) as server, tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "a.glb"
            result = release.download_one(f"{server.base}/a.glb", dest, expected_sha256=wrong,
                                          expected_size=len(data), retries=2)
            self.assertEqual(result["status"], "checksum_mismatch")
            self.assertFalse(dest.exists(), "a file that failed the checksum must not be left behind")
            self.assertEqual(len(server.requests), 2, "the checksum failure was retried from scratch")
            self.assertTrue(all(r["range"] is None for r in server.requests))

    def test_a_size_mismatch_is_detected(self) -> None:
        data = minimal_glb()
        with FakeServer({"a.glb": data}) as server, tempfile.TemporaryDirectory() as tmp:
            result = release.download_one(f"{server.base}/a.glb", Path(tmp) / "a.glb",
                                          expected_sha256=hashlib.sha256(data).hexdigest(),
                                          expected_size=len(data) + 5, retries=1)
            self.assertEqual(result["status"], "size_mismatch")

    def test_corrupted_bytes_fail_the_glb_validation(self) -> None:
        good = minimal_glb()
        corrupt = b"not a glb at all" + b"\x00" * 40
        sha = hashlib.sha256(corrupt).hexdigest()
        with FakeServer({"bad.glb": corrupt}) as server, tempfile.TemporaryDirectory() as tmp:
            result = release.download_one(f"{server.base}/bad.glb", Path(tmp) / "bad.glb",
                                          expected_sha256=sha, expected_size=len(corrupt), retries=1)
            self.assertEqual(result["status"], "invalid_glb")
            self.assertFalse(result["glb"]["valid"])
            self.assertNotEqual(good, corrupt)

    def test_a_partial_file_is_resumed_with_a_range_request(self) -> None:
        data = minimal_glb()
        sha = hashlib.sha256(data).hexdigest()
        with FakeServer({"a.glb": data}) as server, tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "a.glb"
            part = dest.with_name(dest.name + ".part")
            part.write_bytes(data[:20])
            result = release.download_one(f"{server.base}/a.glb", dest,
                                          expected_sha256=sha, expected_size=len(data), resume=True)
            self.assertEqual(result["status"], "verified", result.get("error"))
            self.assertTrue(result["resumed"])
            self.assertEqual(server.requests[0]["range"], "bytes=20-")
            self.assertEqual(dest.read_bytes(), data)

    def test_a_failed_attempt_keeps_the_partial_file_for_the_next_run(self) -> None:
        data = minimal_glb()
        sha = hashlib.sha256(data).hexdigest()

        with FakeServer({"a.glb": data}) as server, tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "a.glb"
            part = dest.with_name(dest.name + ".part")
            part.write_bytes(data[:10])
            # A first attempt that never completes: the URL does not exist, so the attempt fails
            result = release.download_one(f"{server.base}/missing.glb", dest,
                                          expected_sha256=sha, expected_size=len(data), retries=1)
            self.assertEqual(result["status"], "http_error")
            self.assertTrue(part.is_file(), "the partial file must be kept for the next run")

    def test_an_http_error_is_reported_with_its_attempts(self) -> None:
        with FakeServer({}) as server, tempfile.TemporaryDirectory() as tmp:
            result = release.download_one(f"{server.base}/none.glb", Path(tmp) / "none.glb",
                                          expected_sha256="a" * 64, expected_size=10, retries=3)
            self.assertEqual(result["status"], "http_error")
            self.assertEqual(result["attempts"], 3)
            self.assertTrue(result["error"])

    def test_the_fetch_is_bounded_by_assets_and_bytes_and_skips_verified(self) -> None:
        index = {"assets": [
            {"asset_id": "G3D-TEST-A", "asset_type": "complete_vehicle", "download_status": "external_storage",
             "storage": "github_release", "license_type": "CC0-1.0", "component_category": "Complete_Vehicles",
             "asset_url": "https://github.com/o/r/releases/download/t/a.glb", "sha256": "1" * 64,
             "file_size_bytes": 100, "source_url": "https://example.test/a", "metadata_path": "m/a.json"},
            {"asset_id": "G3D-TEST-B", "asset_type": "complete_vehicle", "download_status": "external_storage",
             "storage": "github_release", "license_type": "CC0-1.0", "component_category": "Complete_Vehicles",
             "asset_url": "https://github.com/o/r/releases/download/t/b.glb", "sha256": "2" * 64,
             "file_size_bytes": 100, "source_url": "https://example.test/b", "metadata_path": "m/b.json"},
            {"asset_id": "G3D-TEST-C", "asset_type": "complete_vehicle", "download_status": "external_storage",
             "storage": "github_release", "license_type": "CC0-1.0", "component_category": "Complete_Vehicles",
             "asset_url": "https://github.com/o/r/releases/download/t/c.glb", "sha256": "3" * 64,
             "file_size_bytes": 100, "source_url": "https://example.test/c", "metadata_path": "m/c.json"},
        ]}
        data = minimal_glb()
        sha = hashlib.sha256(data).hexdigest()
        for asset in index["assets"]:
            asset["sha256"] = sha
            asset["file_size_bytes"] = len(data)
        with FakeServer({"a.glb": data, "b.glb": data, "c.glb": data}) as server:
            for asset in index["assets"]:
                asset["asset_url"] = f"{server.base}/{asset['asset_id'][-1].lower()}.glb"
                asset["sha256"] = sha
            state = release.empty_state()
            state = release.run_fetch(index, state, limit=2, max_bytes=10_000, concurrency=2, timeout=10,
                                      retries=1, work_dir=Path(tempfile.mkdtemp()), run_id="test-run",
                                      date="2026-01-01")
            self.assertEqual(state["counts"]["verified"], 2, "the asset limit bounds the run")
            second = release.run_fetch(index, state, limit=2, max_bytes=10_000, concurrency=1, timeout=10,
                                       retries=1, work_dir=Path(tempfile.mkdtemp()), run_id="test-run-2",
                                       date="2026-01-02")
            self.assertEqual(second["counts"]["verified"], 3)
            self.assertEqual(len(second["runs"]), 2)
            third = release.run_fetch(index, second, limit=5, max_bytes=10_000, concurrency=1, timeout=10,
                                      retries=1, work_dir=Path(tempfile.mkdtemp()), run_id="test-run-3",
                                      date="2026-01-03")
            self.assertEqual(len(third["runs"]), 3)
            self.assertEqual((third["runs"][-1]["selected"]), 0, "a verified asset is not downloaded again")

    def test_a_byte_budget_bounds_the_run(self) -> None:
        data = minimal_glb()
        sha = hashlib.sha256(data).hexdigest()
        index = {"assets": [
            {"asset_id": f"G3D-TEST-{i}", "asset_type": "complete_vehicle", "download_status": "external_storage",
             "storage": "github_release", "license_type": "CC0-1.0", "component_category": "Complete_Vehicles",
             "asset_url": f"https://github.com/o/r/releases/download/t/{i}.glb", "sha256": sha,
             "file_size_bytes": 1000, "source_url": "https://example.test", "metadata_path": "m.json"}
            for i in range(4)
        ]}
        with FakeServer({f"{i}.glb": data for i in range(4)}) as server:
            for i, asset in enumerate(index["assets"]):
                asset["asset_url"] = f"{server.base}/{i}.glb"
                asset["file_size_bytes"] = len(data)
            state = release.run_fetch(index, release.empty_state(), limit=10, max_bytes=len(data) * 2,
                                      concurrency=1, timeout=5, retries=1,
                                      work_dir=Path(tempfile.mkdtemp()), run_id="budget", date="2026-01-01")
            self.assertEqual(state["runs"][-1]["selected"], 2, "two assets fit a budget of two files")
            self.assertEqual(state["counts"]["verified"], 2)
            self.assertEqual(state["counts"]["pending"], 2)

    def test_a_minimal_glb_fixture_parses_with_the_repository_parser(self) -> None:
        report = parse_glb_bytes(minimal_glb(), label="fixture.glb")
        self.assertTrue(report.valid, report.errors)
        self.assertEqual(report.nodes, 1)
        self.assertEqual(report.meshes, 1)
        self.assertEqual(report.triangles, 1)


if __name__ == "__main__":
    unittest.main()
