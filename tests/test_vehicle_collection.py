"""Complete-vehicle collection tests (Phase 5.3): every photograph and every GLB
must exist, hash correctly, carry a licence and a source, and no SHA-256 may repeat."""
from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets" / "vehicles"
DATA = ROOT / "data" / "collection"
CATALOG = ROOT / "07_TOOLS_AND_CONVERSION" / "Collection" / "vehicle_catalog.json"
VIEWER = ROOT / "viewer" / "index.html"
sys.path.insert(0, str(ROOT / "07_TOOLS_AND_CONVERSION" / "GLB_Optimization"))
from glb_parser import parse_glb  # noqa: E402

MIN_TRIANGLES = 1000
ALLOWED_LICENCES = {"CC0", "CC0-1.0", "CC-BY-4.0", "CC BY 2.0", "CC BY 3.0", "CC BY 4.0",
                    "CC BY-SA 2.0", "CC BY-SA 3.0", "CC BY-SA 4.0", "Public domain", "CC-BY-SA-4.0",
                    "MIT", "Apache-2.0"}
VIEWS = {"front", "rear", "side", "three_quarter", "interior", "unclassified"}
AVAILABILITY = {"images_and_glb", "images_only", "glb_only", "neither"}


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


class VehicleCollectionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.catalog = load(CATALOG) or {}
        cls.index = load(DATA / "index.json") or {}
        cls.ledger = load(DATA / "ledger.json") or {}
        cls.assets_index = load(ASSETS / "index.json") or {}
        cls.vehicles = cls.index.get("vehicles") or []
        cls.by_id = {str(v.get("vehicle_id")): v for v in cls.vehicles}

    def test_the_collection_documents_exist_and_the_index_lists_every_ledger_vehicle(self) -> None:
        for path in (DATA / "index.json", DATA / "ledger.json", ASSETS / "index.json",
                     ROOT / "reports" / "phase5_3" / "COLLECTION_REPORT.md"):
            self.assertTrue(path.is_file(), f"{path.relative_to(ROOT)} is missing")
        self.assertEqual(self.index.get("schema_version"), "1.0")
        self.assertEqual(set(self.by_id), set((self.ledger.get("vehicles") or {}).keys()))
        self.assertEqual(self.assets_index.get("counts"), self.index.get("counts"))

    def test_the_catalog_is_well_formed(self) -> None:
        makers = {str(m["id"]): m for m in self.catalog.get("manufacturers") or []}
        self.assertGreater(len(makers), 40, "the catalog is expected to cover global manufacturers")
        regions = self.catalog.get("regions") or {}
        country_region = {country: region for region, countries in regions.items() for country in countries}
        ids = set()
        for vehicle in self.catalog.get("vehicles") or []:
            vid = str(vehicle["vehicle_id"])
            self.assertNotIn(vid, ids, f"duplicate catalog vehicle id {vid}")
            ids.add(vid)
            self.assertIn(str(vehicle["manufacturer_id"]), makers, vid)
            self.assertTrue(vehicle.get("brand"), vid)
            self.assertTrue(vehicle.get("model"), vid)
            self.assertIn(vehicle.get("category"), self.catalog.get("categories"), vid)
            self.assertIn(vehicle.get("fuel"), self.catalog.get("fuels"), vid)
            maker = makers[str(vehicle["manufacturer_id"])]
            self.assertEqual(vehicle["brand"], maker["name"], vid)
            self.assertIn(maker["country"], country_region, vid)
            self.assertTrue(vehicle.get("commons_query"), vid)

    def test_every_collection_vehicle_has_a_metadata_file_and_a_consistent_availability(self) -> None:
        for vid, vehicle in self.by_id.items():
            self.assertIn(vehicle.get("availability"), AVAILABILITY, vid)
            images = vehicle.get("images") or []
            glb = vehicle.get("glb")
            expected = ("images_and_glb" if images and glb else "images_only" if images
                        else "glb_only" if glb else "neither")
            self.assertEqual(vehicle["availability"], expected, f"{vid}: availability")
            directory = ROOT / str(vehicle.get("directory") or "")
            self.assertTrue(directory.is_dir(), f"{vid}: directory is missing: {vehicle.get('directory')}")
            metadata_path = ROOT / str(vehicle.get("metadata_path") or "")
            self.assertTrue(metadata_path.is_file(), f"{vid}: metadata.json is missing")
            metadata = load(metadata_path) or {}
            self.assertEqual(metadata.get("canonical_vehicle_id"), vid, f"{vid}: metadata id")
            self.assertEqual(metadata.get("availability"), vehicle["availability"], f"{vid}: metadata availability")
            self.assertEqual(len(metadata.get("images") or []), len(images), f"{vid}: metadata image count")
            if images:
                self.assertTrue((directory / "images").is_dir(), f"{vid}: images/ is missing")
            if glb:
                self.assertTrue((directory / "3d").is_dir(), f"{vid}: 3d/ is missing")
            self.assertTrue(vehicle.get("brand"), vid)
            self.assertTrue(vehicle.get("model"), vid)

    def test_every_photograph_exists_hashes_matches_and_carries_its_licence(self) -> None:
        checked = 0
        allowed = set(self.catalog.get("allowed_image_licences") or [])
        for vid, vehicle in self.by_id.items():
            for image in vehicle.get("images") or []:
                checked += 1
                path = ROOT / str(image.get("file") or "")
                self.assertTrue(path.is_file(), f"{vid}: image file is missing: {image.get('file')}")
                self.assertIn(image.get("view"), VIEWS, f"{vid}: view {image.get('view')!r}")
                self.assertIn(str(image.get("licence")), ALLOWED_LICENCES, f"{vid}: licence {image.get('licence')!r}")
                self.assertTrue(str(image.get("source") or ""), f"{vid}: image has no source")
                self.assertEqual(sha256_of(path), image.get("sha256"), f"{vid}: image sha256 mismatch")
                self.assertEqual(path.stat().st_size, int(image.get("bytes") or 0), f"{vid}: image size")
                if image.get("source") == "wikimedia_commons":
                    self.assertIn(str(image.get("licence")), allowed, f"{vid}: Commons licence not allowed")
                    self.assertTrue(str(image.get("source_page") or "").startswith("https://commons.wikimedia.org/"),
                                    f"{vid}: no Commons page")
                self.assertLessEqual(path.stat().st_size, 2 * 1024 * 1024, f"{vid}: image larger than 2 MiB")
        self.assertGreater(checked, 0, "no photograph was collected")

    def test_every_glb_exists_parses_and_is_a_complete_vehicle(self) -> None:
        checked = 0
        for vid, vehicle in self.by_id.items():
            glb = vehicle.get("glb")
            if not glb:
                continue
            checked += 1
            path = ROOT / str(glb.get("file") or "")
            self.assertTrue(path.is_file(), f"{vid}: GLB is missing: {glb.get('file')}")
            self.assertEqual(sha256_of(path), glb.get("sha256"), f"{vid}: GLB sha256 mismatch")
            self.assertEqual(path.stat().st_size, int(glb.get("bytes") or 0), f"{vid}: GLB size")
            self.assertIn(str(glb.get("licence")), ALLOWED_LICENCES, f"{vid}: GLB licence {glb.get('licence')!r}")
            self.assertTrue(str(glb.get("source") or ""), f"{vid}: GLB has no source")
            report = parse_glb(path)
            self.assertTrue(report.valid, f"{vid}: GLB is not valid: {report.errors}")
            self.assertGreaterEqual(report.meshes, 1, f"{vid}: no mesh")
            self.assertGreaterEqual(report.triangles, MIN_TRIANGLES, f"{vid}: {report.triangles} triangles")
            self.assertEqual(report.nodes, int(glb.get("nodes") or 0), f"{vid}: node count")
            self.assertLessEqual(path.stat().st_size, 20 * 1024 * 1024, f"{vid}: GLB larger than 20 MiB")
        self.assertGreater(checked, 0, "no complete-vehicle GLB was collected")

    def test_no_sha256_is_stored_twice(self) -> None:
        seen: dict[str, str] = {}
        for vid, vehicle in self.by_id.items():
            for image in vehicle.get("images") or []:
                sha = str(image.get("sha256") or "")
                self.assertNotIn(sha, seen, f"{vid}: image duplicates {seen.get(sha)}")
                seen[sha] = f"{vid} image"
            glb = vehicle.get("glb")
            if glb:
                sha = str(glb.get("sha256") or "")
                self.assertNotIn(sha, seen, f"{vid}: GLB duplicates {seen.get(sha)}")
                seen[sha] = f"{vid} GLB"

    def test_the_index_counts_are_recomputed_from_the_vehicles(self) -> None:
        counts = self.index.get("counts") or {}
        vehicles = self.vehicles
        self.assertEqual(counts.get("vehicles"), len(vehicles))
        self.assertEqual(counts.get("images"), sum(len(v.get("images") or []) for v in vehicles))
        self.assertEqual(counts.get("glb_models"), sum(1 for v in vehicles if v.get("glb")))
        self.assertEqual(counts.get("vehicles_with_images"),
                         sum(1 for v in vehicles if v.get("images")))
        self.assertEqual(counts.get("vehicles_with_glb"), sum(1 for v in vehicles if v.get("glb")))
        self.assertEqual(counts.get("vehicles_with_both"),
                         sum(1 for v in vehicles if v.get("images") and v.get("glb")))
        self.assertEqual(counts.get("vehicles_with_neither"),
                         sum(1 for v in vehicles if not v.get("images") and not v.get("glb")))
        self.assertEqual(counts.get("brands"), len({v.get("brand") for v in vehicles}))
        self.assertEqual(counts.get("models"), len({(v.get("brand"), v.get("model")) for v in vehicles}))
        self.assertEqual(counts.get("generations"),
                         len({(v.get("brand"), v.get("model"), v.get("generation")) for v in vehicles}))
        self.assertEqual(counts.get("complete_vehicles_verified"), counts.get("glb_models"))
        self.assertEqual(sum((self.index.get("by_brand") or {}).values()), len(vehicles))
        self.assertEqual(sum((self.index.get("by_region") or {}).values()), len(vehicles))

    def test_the_ledger_counts_match_the_index_and_the_source_totals_add_up(self) -> None:
        self.assertEqual(self.ledger.get("counts"), self.index.get("counts"))
        sources = self.ledger.get("sources") or {}
        commons = sources.get("wikimedia_commons") or {}
        self.assertEqual(commons.get("acquired"),
                         sum(1 for v in self.vehicles for i in v.get("images") or []
                             if i.get("source") == "wikimedia_commons"))
        repo = sources.get("repository_complete_vehicles") or {}
        self.assertGreaterEqual(repo.get("copied", 0),
                                sum(1 for v in self.vehicles if v.get("glb") and v["glb"].get("source") == "repository_complete_vehicles"))
        mint = sources.get("mint_free_3d_models") or {}
        self.assertEqual(mint.get("downloaded", 0),
                         sum(1 for v in self.vehicles if v.get("glb") and v["glb"].get("source") == "mint_free_3d_models"))
        self.assertIsInstance(self.ledger.get("runs"), list)
        for run in self.ledger["runs"]:
            for key in ("run_id", "date", "images", "repository_glbs", "release_glbs", "bytes"):
                self.assertIn(key, run)

    def test_the_viewer_has_the_vehicle_collection_tab(self) -> None:
        source = VIEWER.read_text(encoding="utf-8")
        for element_id in ("vehiclesPanel", "vehicleSearch", "vBrand", "vCountry", "vCategory", "vFuel",
                           "vYear", "vAvail", "vehicleList", "vehicleDetail", "vehicleGallery",
                           "vehicleImage", "vehicleShow3d", "vehicleFullscreen"):
            self.assertIn(f'id="{element_id}"', source, f"the viewer has no {element_id}")
        self.assertIn("data-mode=\"vehicles\"", source)
        self.assertIn("'../data/collection/index.json'", source)
        self.assertIn("function renderVehicleList", source)
        self.assertIn("function selectVehicleRecord", source)
        self.assertIn("function loadVehicleGlb", source)
        self.assertIn("requestFullscreen", source)
        for label in ("images_and_glb", "images_only", "glb_only", "neither"):
            self.assertIn(label, source)


if __name__ == "__main__":
    unittest.main()
