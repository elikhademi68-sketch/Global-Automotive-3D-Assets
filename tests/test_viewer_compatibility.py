"""Viewer compatibility tests: what the viewer reads must exist and be wired.

Standard library only. Run with: python3 -m unittest discover -s tests
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VIEWER = ROOT / "viewer" / "index.html"

# Every relative data path the viewer fetches, as written in its source.
DATA_PATHS = [
    "../ASSET_INDEX.json",
    "../data/vehicles/index.json",
    "../data/manufacturers/index.json",
    "../data/compatibility/index.json",
    "../data/exploded/index.json",
    "../data/hierarchy/index.json",
    "../data/exploded/assemblies.json",
    "../data/iran_vehicles/index.json",
    "../data/systems/index.json",
    "../data/oem/index.json",
    "../data/mechanical/validation.json",
    "../data/compatibility/engine.json",
    "../data/collection/index.json",
]
DATA_PREFIXES = [
    "../data/components/",
    "../data/compatibility/vehicles/",
]


class ViewerCompatibilityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.source = VIEWER.read_text(encoding="utf-8")
        cls.index = json.loads((ROOT / "ASSET_INDEX.json").read_text(encoding="utf-8"))

    def test_the_viewer_page_exists(self) -> None:
        self.assertTrue(VIEWER.is_file(), "viewer/index.html is missing")
        self.assertIn("<!doctype html>", self.source)

    def test_every_fetched_data_path_exists_on_disk(self) -> None:
        for rel in DATA_PATHS:
            self.assertIn(f"'{rel}'", self.source, f"the viewer no longer reads {rel}")
            path = (VIEWER.parent / rel).resolve()
            self.assertTrue(path.is_file(), f"{rel} is missing")

    def test_every_fetched_data_prefix_exists_on_disk(self) -> None:
        for rel in DATA_PREFIXES:
            self.assertIn(f"'{rel}'", self.source, f"the viewer no longer reads {rel}")
            directory = (VIEWER.parent / rel).resolve()
            self.assertTrue(directory.is_dir(), f"{rel} is missing")

    def test_the_viewer_supports_the_stored_asset_formats(self) -> None:
        # The SimReady GLBs declare these extensions; the viewer must be able to
        # decode them or those assets cannot load.
        for marker in ("MeshoptDecoder", "EXT_meshopt_compression", "meshopt_decoder"):
            self.assertIn(marker, self.source)
        self.assertIn("setMeshoptDecoder", self.source)

    def test_the_viewer_has_the_expected_controls(self) -> None:
        for element_id in ("q", "brand", "vehicle", "year", "category", "accuracy",
                           "licence", "compat", "copyLink", "xray", "explode",
                           "cmpA", "cmpB", "compareBtn", "systemList", "iranList", "tree"):
            self.assertIn(f"id=\"{element_id}\"", self.source, f"missing control {element_id}")

    def test_the_viewer_exposes_the_test_hooks(self) -> None:
        for marker in ("window.__viewerState", "window.__viewerApi", "loadAssetId"):
            self.assertIn(marker, self.source)

    def test_the_viewer_reads_the_compatibility_parameter_both_ways(self) -> None:
        # The URL writes ?compatibility= and the load side reads it; ?compat= is
        # still accepted for an older shared link.
        self.assertIn("params.set('compatibility'", self.source)
        self.assertIn("params.get('compatibility')", self.source)
        self.assertIn("params.get('compat')", self.source)

    def test_the_viewer_searches_every_recorded_field(self) -> None:
        for marker in ("oem_part_number", "alternative_part_numbers", "superseded_part_numbers"):
            self.assertIn(marker, self.source, f"the search does not read {marker}")

    def test_the_viewer_keeps_the_visual_only_comparison_warning(self) -> None:
        self.assertIn("Visual comparison only", self.source)
        self.assertIn("not an interchangeability or fitment claim", self.source)

    def test_the_viewer_counts_assets_from_the_index(self) -> None:
        self.assertIn("index.assets || []", self.source)
        self.assertEqual(self.index["summary"]["total_assets"], len(self.index["assets"]))

    def test_a_complete_vehicle_has_no_compatibility_state_in_the_viewer(self) -> None:
        # A compatibility state is a component-record fact. A complete vehicle has
        # no component record, so the viewer must not print a state for it.
        self.assertIn("not applicable (complete vehicle)", self.source)
        self.assertIn("compatibility_state: record ? record.compatibility_state : null", self.source)

    def test_preview_paths_in_the_index_exist(self) -> None:
        checked = 0
        for asset in self.index["assets"]:
            path = asset.get("preview_path")
            if not path:
                continue
            checked += 1
            self.assertTrue((ROOT / str(path)).is_file(),
                            f"{asset.get('asset_id')}: preview {path} is missing")
        self.assertGreater(checked, 0, "no stored preview image was found")


if __name__ == "__main__":
    unittest.main()
