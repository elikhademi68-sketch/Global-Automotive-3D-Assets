"""Asset integrity tests: every stored asset has a consistent record and file.

Standard library only. Run with: python3 -m unittest discover -s tests
"""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSET_ROOTS = [
    "01_FOREIGN_VEHICLES",
    "02_IRAN_MARKET_VEHICLES",
    "03_GENERIC_AUTOMOTIVE_COMPONENTS",
    "04_CAD_ASSETS",
    "05_GLB_ASSETS",
]
REQUIRED_METADATA_KEYS = [
    "asset_id", "asset_type", "brand", "vehicle_model", "model_year",
    "vehicle_generation", "component_name", "component_category",
    "original_file_format", "converted_file_format", "source_url", "author",
    "license_type", "commercial_use_permitted", "file_size_bytes",
    "polygon_count", "texture_info", "units_and_dimensions", "accuracy_class",
    "compatibility", "download_status", "validation_status", "local_path",
    "sha256",
]
ALLOWED_ACCURACY = {"A", "B", "C", "D"}
ALLOWED_ASSET_TYPES = {"complete_vehicle", "component", "cad_assembly", "exploded_view"}
ALLOWED_DOWNLOAD_STATUS = {"downloaded", "external_storage", "external_link_only", "not_downloaded"}
ALLOWED_LICENSES = {
    "CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "MIT", "Apache-2.0",
    "Public-Domain", "External-Only-Unverified",
}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class AssetIntegrityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.index = load(ROOT / "ASSET_INDEX.json")
        cls.assets = cls.index["assets"]
        cls.meta_paths = sorted(
            path for root in ASSET_ROOTS for path in (ROOT / root).rglob("metadata.json")
        )
        cls.metas = [load(path) for path in cls.meta_paths]

    def test_index_has_one_entry_per_metadata_file(self) -> None:
        self.assertEqual(len(self.assets), len(self.meta_paths))
        self.assertEqual(self.index["summary"]["total_assets"], len(self.meta_paths))

    def test_asset_ids_are_unique(self) -> None:
        ids = [str(a["asset_id"]) for a in self.assets]
        self.assertEqual(len(ids), len(set(ids)), "asset_id is repeated in ASSET_INDEX.json")
        meta_ids = [str(m.get("asset_id")) for m in self.metas]
        self.assertEqual(len(meta_ids), len(set(meta_ids)), "asset_id is repeated in metadata.json files")

    def test_index_and_metadata_ids_agree(self) -> None:
        self.assertEqual({str(a["asset_id"]) for a in self.assets},
                         {str(m.get("asset_id")) for m in self.metas})

    def test_every_metadata_has_the_required_keys(self) -> None:
        for path, meta in zip(self.meta_paths, self.metas):
            missing = [key for key in REQUIRED_METADATA_KEYS if key not in meta]
            self.assertEqual(missing, [], f"{path.relative_to(ROOT)}: missing {missing}")

    def test_metadata_values_are_in_the_allowed_sets(self) -> None:
        for path, meta in zip(self.meta_paths, self.metas):
            where = path.relative_to(ROOT).as_posix()
            self.assertIn(meta.get("accuracy_class"), ALLOWED_ACCURACY, where)
            self.assertIn(meta.get("asset_type"), ALLOWED_ASSET_TYPES, where)
            self.assertIn(meta.get("download_status"), ALLOWED_DOWNLOAD_STATUS, where)
            self.assertIn(meta.get("license_type"), ALLOWED_LICENSES, where)
            self.assertIsInstance(meta.get("commercial_use_permitted"), bool, where)

    def test_every_metadata_path_in_the_index_exists(self) -> None:
        for asset in self.assets:
            path = ROOT / str(asset.get("metadata_path") or "")
            self.assertTrue(path.is_file(), f"{asset.get('asset_id')}: {asset.get('metadata_path')}")

    def test_every_downloaded_asset_file_exists(self) -> None:
        for asset in self.assets:
            if asset.get("download_status") != "downloaded":
                continue
            local = asset.get("local_path")
            if not local:
                continue
            path = ROOT / str(local)
            self.assertTrue(path.is_file(), f"{asset.get('asset_id')}: {local}")
            self.assertGreater(path.stat().st_size, 0, f"{asset.get('asset_id')}: empty file")

    def test_every_release_asset_has_a_url(self) -> None:
        for asset in self.assets:
            if asset.get("download_status") != "external_storage":
                continue
            self.assertTrue(str(asset.get("asset_url") or "").startswith("https://"),
                            f"{asset.get('asset_id')}: no https asset_url")

    def test_sha256_is_recorded_for_every_asset(self) -> None:
        pattern = re.compile(r"^[0-9a-f]{64}$")
        for asset in self.assets:
            self.assertRegex(str(asset.get("sha256") or ""), pattern,
                             f"{asset.get('asset_id')}: sha256 not recorded")

    def test_attribution_text_is_recorded_where_required(self) -> None:
        for path, meta in zip(self.meta_paths, self.metas):
            if meta.get("attribution_required") is not True:
                continue
            where = path.relative_to(ROOT).as_posix()
            self.assertTrue(str(meta.get("attribution_text") or "").strip(),
                            f"{where}: attribution required but no attribution text")
            self.assertTrue(str(meta.get("author") or "").strip(), f"{where}: no author")

    def test_no_asset_binary_is_stored_above_the_size_limit(self) -> None:
        for asset in self.assets:
            size = asset.get("file_size_bytes") or 0
            self.assertLessEqual(int(size), 100 * 1024 * 1024,
                                 f"{asset.get('asset_id')}: over 100 MiB")


if __name__ == "__main__":
    unittest.main()
