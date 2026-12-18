"""Acquisition engine tests (Phase 5.4 / 5.5): the discovery sources, the name and
licence rules, the glTF to GLB conversion, the discovery cache, the asset mapping
audit and the partial-model rule must agree with the committed collection."""
from __future__ import annotations

import base64
import hashlib
import json
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "collection"
COLLECTION = ROOT / "07_TOOLS_AND_CONVERSION" / "Collection"
CATALOG = COLLECTION / "vehicle_catalog.json"
sys.path.insert(0, str(COLLECTION))
sys.path.insert(0, str(ROOT / "07_TOOLS_AND_CONVERSION" / "GLB_Optimization"))
import collect_vehicles as engine  # noqa: E402
from glb_parser import parse_glb_bytes  # noqa: E402

ALLOWED_LICENCES = {"CC0", "CC0-1.0", "CC-BY-4.0", "CC BY 2.0", "CC BY 3.0", "CC BY 4.0",
                    "CC BY-SA 2.0", "CC BY-SA 3.0", "CC BY-SA 4.0", "Public domain", "CC-BY-SA-4.0",
                    "MIT", "Apache-2.0"}
IMAGE_SOURCES = {"wikimedia_commons", "repository_complete_vehicles", "mint_free_3d_models",
                 "github_discovered_vehicles", "huggingface_datasets", "sketchfab_discovered"}
GLB_SOURCE_KEYS = {
    "github_discovered_vehicles": "downloaded",
    "huggingface_datasets": "downloaded",
    "sketchfab_discovered": "downloaded",
}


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


def build_glb(mesh_name: str, triangles: int = 1) -> bytes:
    """Build a small valid GLB with one mesh of the given name and triangle count."""
    positions: list[float] = []
    indices: list[int] = []
    for _ in range(triangles):
        base = len(positions) // 3
        positions.extend([0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0])
        indices.extend([base, base + 1, base + 2])
    pos = struct.pack("<%df" % len(positions), *positions)
    idx = struct.pack("<%dH" % len(indices), *indices)
    if len(idx) % 4:
        idx += b"\x00" * (4 - len(idx) % 4)
    binary = pos + idx
    gltf = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "meshes": [{"name": mesh_name, "primitives": [
            {"attributes": {"POSITION": 0}, "indices": 1, "mode": 4}]}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": triangles * 3, "type": "VEC3",
             "min": [0.0, 0.0, 0.0], "max": [1.0, 1.0, 0.0]},
            {"bufferView": 1, "componentType": 5123, "count": len(indices), "type": "SCALAR"},
        ],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(pos)},
            {"buffer": 0, "byteOffset": len(pos), "byteLength": len(idx)},
        ],
        "buffers": [{"uri": "data:application/octet-stream;base64,"
                            + base64.b64encode(binary).decode("ascii"), "byteLength": len(binary)}],
    }
    return engine.gltf_to_glb(json.dumps(gltf).encode("utf-8"), "https://example.org/", lambda uri: b"")


class AcquisitionEngineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.catalog = load(CATALOG) or {}
        cls.index = load(DATA / "index.json") or {}
        cls.ledger = load(DATA / "ledger.json") or {}
        cls.discovery = load(DATA / "discovery.json") or {}
        cls.vehicles = cls.index.get("vehicles") or []

    def test_the_phase5_4_sources_are_recorded_in_the_ledger(self) -> None:
        sources = self.ledger.get("sources") or {}
        self.assertIn("wikimedia_commons", sources)
        self.assertIsInstance(sources["wikimedia_commons"], dict)
        github = sources.get("github_discovered_vehicles")
        hf = sources.get("huggingface_datasets")
        sketchfab = sources.get("sketchfab_discovered")
        if github is None and hf is None and sketchfab is None:
            # a ledger written before the Phase 5.4 engine ran: nothing acquired yet
            self.assertEqual(self.discovery.get("schema_version"), "1.0")
            return
        self.assertIsInstance(github, dict)
        self.assertIsInstance(hf, dict)
        self.assertIsInstance(sketchfab, dict)
        for key in ("search_queries", "repositories", "considered", "downloaded", "converted_from_gltf",
                    "rejected_part", "rejected_irrelevant", "rejected_licence", "rejected_incomplete_model",
                    "skipped_existing", "skipped_duplicate", "skipped_too_large", "skipped_cached", "failed",
                    "bytes"):
            self.assertIn(key, github)
        for key in ("search_queries", "datasets", "considered", "downloaded", "converted_from_gltf",
                    "rejected_licence", "skipped_gated", "rejected_incomplete_model", "failed", "bytes"):
            self.assertIn(key, hf)
        for key in ("search_queries", "models_recorded", "compatible_licence_models", "downloaded",
                    "not_downloaded", "failed", "bytes"):
            self.assertIn(key, sketchfab)
        github = sources["github_discovered_vehicles"]
        hf = sources["huggingface_datasets"]
        sketchfab = sources["sketchfab_discovered"]
        self.assertEqual(github.get("downloaded", 0),
                         sum(1 for v in self.vehicles if v.get("glb")
                             and v["glb"].get("source") == "github_discovered_vehicles"))
        self.assertEqual(hf.get("downloaded", 0),
                         sum(1 for v in self.vehicles if v.get("glb")
                             and v["glb"].get("source") == "huggingface_datasets"))
        self.assertEqual(sketchfab.get("downloaded", 0),
                         sum(1 for v in self.vehicles if v.get("glb")
                             and v["glb"].get("source") == "sketchfab_discovered"))
        self.assertGreaterEqual(sketchfab.get("search_queries", 0), 0)
        self.assertEqual(sketchfab.get("models_recorded", 0),
                         len((self.discovery.get("sketchfab_models") or {})))

    def test_every_stored_file_uses_a_known_source_and_an_allowed_licence(self) -> None:
        for vehicle in self.vehicles:
            vid = vehicle.get("vehicle_id")
            for image in vehicle.get("images") or []:
                self.assertIn(image.get("source"), IMAGE_SOURCES, f"{vid}: image source")
                self.assertIn(str(image.get("licence")), ALLOWED_LICENCES, f"{vid}: image licence")
            glb = vehicle.get("glb")
            if not glb:
                continue
            self.assertIn(glb.get("source"), engine.GLB_SOURCES, f"{vid}: GLB source")
            self.assertIn(str(glb.get("licence")), ALLOWED_LICENCES, f"{vid}: GLB licence")
            if glb.get("source") in GLB_SOURCE_KEYS:
                self.assertTrue(str(glb.get("licence_basis") or ""), f"{vid}: no licence basis")
                self.assertTrue(str(glb.get("source_page") or "").startswith("https://"),
                                f"{vid}: no source page")

    def test_the_discovery_cache_is_well_formed(self) -> None:
        discovery = self.discovery
        self.assertEqual(discovery.get("schema_version"), "1.0")
        for key in ("github_repositories", "huggingface_datasets", "sketchfab_models"):
            self.assertIsInstance(discovery.get(key), dict, f"discovery has no {key}")
        for name, entry in (discovery.get("github_repositories") or {}).items():
            self.assertIn("/", name)
            self.assertTrue(str(entry.get("checked") or ""), f"{name}: no checked date")
            self.assertIn(entry.get("status"), {"scanned", "partial", "rejected_licence"}, f"{name}: status")
        for name, entry in (discovery.get("huggingface_datasets") or {}).items():
            self.assertIn("/", name)
            self.assertIn(entry.get("status"), {"scanned", "partial", "rejected_licence", "gated"},
                          f"{name}: status")
        for uid, entry in (discovery.get("sketchfab_models") or {}).items():
            self.assertEqual(str(entry.get("uid")), uid)
            self.assertIn("status", entry)

    def test_the_engine_searched_the_discovery_sources(self) -> None:
        sources = self.ledger.get("sources") or {}
        github = sources.get("github_discovered_vehicles") or {}
        sketchfab = sources.get("sketchfab_discovered") or {}
        if not (self.discovery.get("github_repositories")):
            # before the first discovery run the counters are zero, never negative
            self.assertEqual(github.get("downloaded", 0), 0)
        if not (self.discovery.get("sketchfab_models")):
            self.assertEqual(sketchfab.get("models_recorded", 0), 0)
        runs = self.ledger.get("runs") or []
        for run in runs:
            for key in ("images", "repository_glbs", "release_glbs", "bytes"):
                self.assertIn(key, run)

    def test_the_catalog_covers_the_new_manufacturers(self) -> None:
        makers = {str(m["id"]): m for m in self.catalog.get("manufacturers") or []}
        vehicles = self.catalog.get("vehicles") or []
        self.assertGreaterEqual(len(makers), 72)
        self.assertGreaterEqual(len(vehicles), 87)
        for maker_id in ("acura", "infiniti", "isuzu", "zeekr", "cadillac", "ram", "shelby", "pagani",
                         "abarth", "cupra", "opel", "smart"):
            self.assertIn(maker_id, makers)
            self.assertTrue(any(str(v["manufacturer_id"]) == maker_id for v in vehicles),
                            f"no catalog vehicle for {maker_id}")
        self.assertGreaterEqual(len({str(v["manufacturer_id"]) for v in vehicles}), 69)

    def test_the_candidate_rules_accept_vehicles_and_reject_parts(self) -> None:
        classify = engine.classify_candidate
        self.assertEqual(classify("Vehicles/GLB/02_muscle/muscle_blue.glb", set()), "vehicle")
        self.assertEqual(classify("models/bluehour/bluehour.glb", {"models/bluehour"}), "vehicle")
        self.assertEqual(classify("models/bluehour/bluehour.glb", set()), "rejected_irrelevant")
        self.assertEqual(classify("models/veiculos/carro.glb", set()), "vehicle")
        self.assertEqual(classify("vehicles/car_parts/turbo.glb", set()), "rejected_part")
        self.assertEqual(classify("vehicles/wheel.glb", set()), "rejected_part")
        self.assertEqual(classify("vehicles/bicycle.glb", set()), "skipped_not_automotive")
        self.assertEqual(classify("Animals/GLB/animal_cat.glb", set()), "rejected_irrelevant")

    def test_marker_directories_and_previews(self) -> None:
        markers = engine.marker_directories(["models/bluehour/car.json", "models/broadside/car.json",
                                             "README.md"])
        self.assertEqual(markers, {"models/bluehour", "models/broadside"})
        blobs = {
            "previews/bluehour.png": {"size": 140000},
            "models/bluehour/bluehour.glb": {"size": 700000},
            "models/bluehour/bluehour.txt": {"size": 20},
            "textures/other.png": {"size": 1000},
        }
        self.assertEqual(engine.preview_for("models/bluehour/bluehour.glb", blobs, 2 * 1024 * 1024),
                         "previews/bluehour.png")
        self.assertIsNone(engine.preview_for("models/broadside/broadside.glb", blobs, 2 * 1024 * 1024))

    def test_the_image_rules_classify_views_and_reject_logos(self) -> None:
        self.assertEqual(engine.classify_view("File:2019 BMW 3 Series front.jpg"), "front")
        self.assertEqual(engine.classify_view("File:2019 BMW 3 Series rear.jpg"), "rear")
        self.assertEqual(engine.classify_view("File:2019 BMW 3 Series side.jpg"), "side")
        self.assertEqual(engine.classify_view("File:2019 BMW 3 Series front three-quarter.jpg"),
                         "three_quarter")
        self.assertEqual(engine.classify_view("File:BMW 3 Series interior.jpg"), "interior")
        self.assertTrue(engine.title_is_logo_or_drawing("File:BMW logo.svg"))
        self.assertTrue(engine.title_is_logo_or_drawing("File:Audi emblem.jpg"))
        self.assertTrue(engine.title_is_logo_or_drawing("File:Ferrari 458 drawing.jpg"))
        self.assertFalse(engine.title_is_logo_or_drawing("File:Ferrari 458 Italia front.jpg"))
        queries = engine.query_list_for_vehicle({"brand": "BMW", "model": "3 Series", "generation": "F30",
                                                 "commons_query": "BMW 3 Series F30"})
        self.assertEqual(queries, ["BMW 3 Series F30", "BMW 3 Series"])

    def test_licence_maps_only_produce_allowed_licences(self) -> None:
        for mapping in (engine.GITHUB_LICENCE_MAP, engine.HF_LICENCE_MAP, engine.SKETCHFAB_LICENCE_MAP):
            for licence in mapping.values():
                self.assertIn(licence, ALLOWED_LICENCES)

    def test_derived_identity_uses_the_depicted_category_and_fuel(self) -> None:
        self.assertEqual(engine.discovered_category("caminhao_bombeiros.glb"), "pickup")
        self.assertEqual(engine.discovered_category("onibus.glb"), "van")
        self.assertEqual(engine.discovered_category("carro_eletrico.glb"), "passenger_car")
        self.assertEqual(engine.discovered_fuel("carro_eletrico.glb"), "electric")
        self.assertEqual(engine.discovered_model_name("muscle_blue"), "Muscle Blue")
        self.assertEqual(engine.discovered_model_name("bluehour", "Blue Hour"), "Blue Hour")

    def test_gltf_is_converted_to_a_glb_complete_vehicle(self) -> None:
        positions = struct.pack("<9f", 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0)
        indices = struct.pack("<3H", 0, 1, 2) + b"\x00\x00"
        binary = positions + indices
        uri = "data:application/octet-stream;base64," + base64.b64encode(binary).decode("ascii")
        gltf = {
            "asset": {"version": "2.0"},
            "scene": 0,
            "scenes": [{"nodes": [0]}],
            "nodes": [{"mesh": 0}],
            "meshes": [{"name": "triangle", "primitives": [
                {"attributes": {"POSITION": 0}, "indices": 1, "mode": 4}]}],
            "accessors": [
                {"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3",
                 "min": [0.0, 0.0, 0.0], "max": [1.0, 1.0, 0.0]},
                {"bufferView": 1, "componentType": 5123, "count": 3, "type": "SCALAR"},
            ],
            "bufferViews": [
                {"buffer": 0, "byteOffset": 0, "byteLength": len(positions)},
                {"buffer": 0, "byteOffset": len(positions), "byteLength": 6},
            ],
            "buffers": [{"uri": uri, "byteLength": len(binary)}],
        }
        raw = json.dumps(gltf).encode("utf-8")
        converted = engine.gltf_to_glb(raw, "https://example.org/model/", lambda uri: b"")
        report = parse_glb_bytes(converted, label="converted.glb")
        self.assertTrue(report.valid, report.errors)
        self.assertEqual(report.meshes, 1)
        self.assertEqual(report.triangles, 1)
        self.assertEqual(report.nodes, 1)
        self.assertTrue(report.embedded_binary_chunk)
        self.assertEqual(converted[:4], b"glTF")

    def test_gltf_conversion_embeds_external_buffers_and_images(self) -> None:
        positions = struct.pack("<9f", 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0)
        indices = struct.pack("<3H", 0, 1, 2) + b"\x00\x00"
        binary = positions + indices
        png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32

        def fetch(uri: str) -> bytes:
            if uri.endswith("triangle.bin"):
                return binary
            if uri.endswith("texture.png"):
                return png
            raise AssertionError(uri)

        gltf = {
            "asset": {"version": "2.0"},
            "images": [{"uri": "texture.png"}],
            "textures": [{"source": 0}],
            "materials": [{"pbrMetallicRoughness": {"baseColorTexture": {"index": 0}}}],
            "meshes": [{"name": "triangle", "primitives": [
                {"attributes": {"POSITION": 0}, "indices": 1, "material": 0}]}],
            "accessors": [
                {"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"},
                {"bufferView": 1, "componentType": 5123, "count": 3, "type": "SCALAR"},
            ],
            "bufferViews": [
                {"buffer": 0, "byteOffset": 0, "byteLength": len(positions)},
                {"buffer": 0, "byteOffset": len(positions), "byteLength": 6},
            ],
            "buffers": [{"uri": "triangle.bin", "byteLength": len(binary)}],
        }
        converted = engine.gltf_to_glb(json.dumps(gltf).encode("utf-8"),
                                       "https://example.org/model/", fetch)
        report = parse_glb_bytes(converted, label="converted.glb")
        self.assertTrue(report.valid, report.errors)
        self.assertEqual(report.images, 1)
        self.assertFalse(report.external_image_uris)
        self.assertEqual(report.triangles, 1)
        json_length = int.from_bytes(converted[12:16], "little")
        payload = json.loads(converted[20:20 + json_length].decode("utf-8").rstrip("\x00 "))
        self.assertEqual(len(payload["buffers"]), 1)
        self.assertGreaterEqual(payload["buffers"][0]["byteLength"], len(binary) + len(png))
        for accessor in payload["accessors"]:
            self.assertLess(accessor["bufferView"], len(payload["bufferViews"]))
        self.assertEqual(payload["images"][0]["bufferView"], len(payload["bufferViews"]) - 1)
        self.assertNotIn("uri", payload["images"][0])


    def test_the_mapping_audit_matches_the_ledger(self) -> None:
        mapping = load(DATA / "mapping.json") or {}
        self.assertEqual(mapping.get("schema_version"), "1.0")
        counts = mapping.get("counts") or {}
        self.assertIsInstance(counts, dict)
        entries = {str(e.get("vehicle_id")): e for e in mapping.get("entries") or []}
        glb_vehicles = {v["vehicle_id"]: v for v in self.vehicles if v.get("glb")}
        if counts.get("glb_records"):
            self.assertEqual(set(entries), set(glb_vehicles))
        for vid, entry in entries.items():
            vehicle = glb_vehicles.get(vid)
            self.assertIsNotNone(vehicle, f"{vid}: mapped but no GLB in the index")
            self.assertEqual(entry["glb"]["sha256"], vehicle["glb"]["sha256"], vid)
            match = entry.get("match") or {}
            self.assertIn(match.get("basis"),
                          {"catalog_identity", "source_name_brand_and_model_tokens",
                           "source_asset_identity"}, vid)
            self.assertTrue(match.get("evidence"), f"{vid}: the mapping has no evidence")
            self.assertEqual(bool(entry.get("catalog_vehicle")), bool(vehicle.get("catalog_vehicle")), vid)
        unmatched = {str(e.get("vehicle_id")) for e in mapping.get("unmatched_catalog_glbs") or []}
        self.assertEqual(unmatched, {vid for vid, e in entries.items()
                                     if not e.get("catalog_vehicle")})
        self.assertEqual(counts.get("glb_records", 0), len(entries))
        self.assertEqual(counts.get("catalog_glb_records", 0),
                         sum(1 for e in entries.values() if e.get("catalog_vehicle")))
        self.assertEqual(counts.get("unmatched_catalog_glbs", 0), len(unmatched))

    def test_partial_models_are_valid_and_outside_the_collection(self) -> None:
        ledger = load(DATA / "ledger.json") or {}
        partials = ledger.get("partial_models") or []
        index_counts = (self.index.get("counts") or {})
        if "partial_models" in index_counts:
            self.assertEqual(index_counts.get("partial_models"), len(partials))
        for entry in partials:
            path = ROOT / str(entry.get("file") or "")
            self.assertTrue(path.is_file(), f"{entry.get('partial_id')}: file is missing")
            self.assertEqual(entry.get("classification"), "partial_vehicle")
            self.assertEqual(sha256_of(path), entry.get("sha256"))
            self.assertEqual(path.stat().st_size, int(entry.get("bytes") or 0))
            self.assertIn(str(entry.get("licence")), ALLOWED_LICENCES)
            self.assertTrue(str(entry.get("source_page") or "").startswith("https://"))
            report = parse_glb_bytes(path.read_bytes(), label=str(path))
            self.assertTrue(report.valid, report.errors)
            self.assertGreaterEqual(report.meshes, 1)
            self.assertLess(report.triangles, 1000, f"{entry.get('partial_id')}: not a partial model")
            self.assertTrue((path.parent / "metadata.json").is_file())
            self.assertTrue(str(entry.get("file")).startswith("assets/vehicles_partial/"))

    def test_the_iranian_market_vehicles_are_covered(self) -> None:
        makers = {str(m["id"]): m for m in self.catalog.get("manufacturers") or []}
        vehicles = {str(v["vehicle_id"]): v for v in self.catalog.get("vehicles") or []}
        self.assertGreaterEqual(len(vehicles), 95)
        for vid in ("iran-khodro-tara", "iran-khodro-rana", "iran-khodro-soren", "iran-khodro-peugeot-207",
                    "saipa-tiba", "saipa-saina", "saipa-quick", "pars-khodro-tondar-90"):
            self.assertIn(vid, vehicles, f"the catalog has no {vid}")
            vehicle = vehicles[vid]
            self.assertIn(str(vehicle["manufacturer_id"]), makers)
            self.assertTrue(vehicle.get("commons_query"))
            self.assertIn(vehicle.get("category"), self.catalog.get("categories"))
            self.assertIn(vehicle.get("fuel"), self.catalog.get("fuels"))
        for maker_id in ("iran_khodro", "saipa", "pars_khodro"):
            self.assertIn(maker_id, makers)

    def test_the_catalog_match_needs_a_brand_and_a_strong_model(self) -> None:
        catalog = self.catalog
        vehicle, evidence = engine.catalog_match(catalog, name_text="Toyota Corolla E210",
                                                 path_text="models/corolla.glb")
        self.assertIsNotNone(vehicle)
        self.assertEqual(vehicle["vehicle_id"], "toyota-corolla-e210")
        self.assertTrue(evidence)
        vehicle, _ = engine.catalog_match(catalog, name_text="Ford Mustang S550", path_text="")
        self.assertEqual(vehicle["vehicle_id"], "ford-mustang-s550")
        vehicle, _ = engine.catalog_match(catalog, name_text="Porsche 911 992", path_text="")
        self.assertEqual(vehicle["vehicle_id"], "porsche-911-992")
        vehicle, _ = engine.catalog_match(catalog, name_text="BMW F30", path_text="")
        self.assertEqual(vehicle["vehicle_id"], "bmw-3-series-f30")
        vehicle, _ = engine.catalog_match(catalog, name_text="IKCO Tara", path_text="")
        self.assertEqual(vehicle["vehicle_id"], "iran-khodro-tara")
        vehicle, _ = engine.catalog_match(catalog, name_text="Fiat 500", path_text="")
        self.assertEqual(vehicle["vehicle_id"], "fiat-500-third")
        # a brand and the full model phrase, with the model year inside the catalog years
        vehicle, evidence = engine.catalog_match(catalog, name_text="tesla_2018_model_3",
                                                 path_text="ahnuchen/auto-atlas public/models/tesla_2018_model_3.glb")
        self.assertIsNotNone(vehicle)
        self.assertEqual(vehicle["vehicle_id"], "tesla-model-3")
        self.assertTrue(any("model phrase" in item for item in evidence))
        self.assertTrue(any("model year 2018" in item for item in evidence))
        # brand, model and generation code
        vehicle, evidence = engine.catalog_match(catalog, name_text="free_bmw_m3_e30",
                                                 path_text="ahnuchen/auto-atlas public/models/free_bmw_m3_e30.glb")
        self.assertEqual(vehicle["vehicle_id"], "bmw-m3-e30")
        self.assertTrue(any("generation tokens" in item for item in evidence))
        # weak or ambiguous names never match
        for weak in ("Tesla 3", "Corolla", "Random Car GLB", "Porsche 911", "BMW 3 Series", "Coupé"):
            vehicle, evidence = engine.catalog_match(catalog, name_text=weak, path_text="")
            self.assertIsNone(vehicle, f"{weak!r} matched {vehicle and vehicle.get('vehicle_id')}")
            self.assertEqual(evidence, [])
        # a model year outside the generation years never matches
        vehicle, _ = engine.catalog_match(catalog, name_text="Tesla Model 3 2015", path_text="")
        self.assertIsNone(vehicle)
        # non-production words rule a catalog match out
        vehicle, _ = engine.catalog_match(catalog, name_text="toy BMW M3 E30", path_text="")
        self.assertIsNone(vehicle)

    def test_the_catalog_drives_its_own_search_queries(self) -> None:
        catalog = {"vehicles": [
            {"vehicle_id": "toyota-corolla-e210", "manufacturer_id": "toyota", "brand": "Toyota",
             "model": "Corolla", "generation": "E210", "model_years": "2018-2024"},
            {"vehicle_id": "tesla-model-3", "manufacturer_id": "tesla", "brand": "Tesla",
             "model": "Model 3", "generation": "first generation", "model_years": "2017-"},
        ]}
        exact, broad = engine.catalog_search_queries(catalog, None)
        self.assertIn("toyota corolla e210 glb", exact)
        self.assertIn("toyota corolla glb", broad)
        terms = engine.catalog_search_terms(catalog, None)
        self.assertIn("toyota corolla e210", terms)
        # a vehicle that already holds a complete GLB is not searched again
        ledger = {"vehicles": {"toyota-corolla-e210": {"glb": {"file": "x.glb"}}}}
        exact, broad = engine.catalog_search_queries(catalog, ledger)
        self.assertEqual(exact, [])
        self.assertEqual(broad, ["tesla model 3 glb"])

    def test_a_single_catalog_generation_matches_only_with_the_model_word_in_the_source(self) -> None:
        catalog = self.catalog
        vehicle, evidence = engine.catalog_match(
            catalog, name_text="Lamborghini Aventador car configurator",
            path_text="moizahmad418/aventador-3d-configurator src/static/assets/aventador/model.glb")
        self.assertIsNotNone(vehicle)
        self.assertEqual(vehicle["vehicle_id"], "lamborghini-aventador-lp700-4")
        self.assertTrue(any("only one catalog vehicle" in item for item in evidence))
        # the candidate's own file stem must carry the brand or model token
        self.assertTrue(engine.candidate_path_supports_match(
            vehicle, "src/static/assets/aventador/aventador.glb"))
        self.assertFalse(engine.candidate_path_supports_match(
            vehicle, "src/static/assets/stage/model.glb"))
        # a file named after something else (mudkip.glb) inside a Passat project is not the Passat
        passat, _ = engine.catalog_match(
            catalog, name_text="Volkswagen Passat B8 App Android personal",
            path_text="alebarzal/mi-passat tools/passat-model/assets/mudkip.glb")
        self.assertIsNotNone(passat)
        self.assertFalse(engine.candidate_path_supports_match(
            passat, "tools/passat-model/assets/mudkip.glb"))
        self.assertTrue(engine.candidate_path_supports_match(
            passat, "app/src/main/assets/models/passat_b8.glb"))
        # a numeric model never uses the single-generation rule (Porsche 911 stays ambiguous)
        vehicle, _ = engine.catalog_match(catalog, name_text="Porsche 911", path_text="")
        self.assertIsNone(vehicle)

    def test_the_permissive_licences_are_accepted_with_attribution(self) -> None:
        self.assertEqual(engine.GITHUB_LICENCE_MAP.get("mit"), "MIT")
        self.assertEqual(engine.GITHUB_LICENCE_MAP.get("apache-2.0"), "Apache-2.0")
        for licence in ("MIT", "Apache-2.0"):
            self.assertIn(licence, ALLOWED_LICENCES)
            self.assertNotIn(licence, {"CC0-1.0", "CC0", "Public domain"})

    def test_the_readme_licence_statement_is_read_per_model(self) -> None:
        readme = "\n".join([
            "| Model | Parts | Triangles | Source | License |",
            "|---|---|---|---|---|",
            "| Chery Arrizo 8 290T (2023) | 102 | 332k | Sketchfab community | See model page |",
            "| BMW M3 E30 (1986–1991) | 26 | 115k | Martin Trafas (TinoD2) | CC BY 4.0 |",
            "| Tesla Model 3 (2018) | 162 | 684k | Ameer Studio (uchiha.321abc) | CC BY 4.0 |",
        ])
        self.assertEqual(engine.readme_licence_for(readme, "public/models/free_bmw_m3_e30.glb")[0], "CC-BY-4.0")
        tesla_hit = engine.readme_licence_for(readme, "public/models/tesla_2018_model_3.glb")
        self.assertEqual(tesla_hit[0], "CC-BY-4.0")
        self.assertIn("Tesla Model 3 (2018)", tesla_hit[1])
        self.assertEqual(engine.readme_licence_for(readme, "free_bmw_m3_e30.glb")[0], "CC-BY-4.0")
        # the Chery row states no licence
        self.assertIsNone(engine.readme_licence_for(readme, "2023_chery_arrizo_8_290t.glb"))
        # another model of the same brand must not inherit a licence
        self.assertIsNone(engine.readme_licence_for(readme, "tesla_2018_model_y.glb"))
        self.assertIsNone(engine.readme_licence_for("", "free_bmw_m3_e30.glb"))

    def test_objects_and_stl_are_converted_to_valid_glb(self) -> None:
        obj = "\n".join([
            "# simple quad",
            "v 0 0 0",
            "v 1 0 0",
            "v 1 1 0",
            "v 0 1 0",
            "f 1 2 3 4",
        ]).encode("utf-8")
        converted = engine.obj_to_glb(obj, "quad")
        report = parse_glb_bytes(converted, label="obj.glb")
        self.assertTrue(report.valid, report.errors)
        self.assertEqual(report.meshes, 1)
        self.assertEqual(report.triangles, 2)
        # binary STL with one triangle
        header = b"solid test".ljust(80, b"\x00")
        tri = struct.pack("<12fH", 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0)
        stl = header + struct.pack("<I", 1) + tri
        converted = engine.stl_to_glb(stl, "triangle")
        report = parse_glb_bytes(converted, label="stl.glb")
        self.assertTrue(report.valid, report.errors)
        self.assertEqual(report.triangles, 1)
        # ASCII STL
        ascii_stl = ("solid t\nfacet normal 0 0 1\nouter loop\nvertex 0 0 0\nvertex 1 0 0\n"
                     "vertex 0 1 0\nendloop\nendfacet\nendsolid t\n").encode("utf-8")
        with self.assertRaises(ValueError):
            engine.obj_to_glb(b"v 0 0 0\n")  # no faces
        report = parse_glb_bytes(engine.stl_to_glb(ascii_stl, "triangle"), label="ascii.glb")
        self.assertTrue(report.valid, report.errors)
        self.assertEqual(report.triangles, 1)

    def test_the_glb_classification_separates_complete_partial_and_parts(self) -> None:
        complete = engine.classify_glb_asset(build_glb("car body", 1000), "model.glb")
        self.assertEqual(complete["classification"], "complete_vehicle")
        self.assertGreaterEqual(complete["evidence"]["triangles"], 1000)
        partial = engine.classify_glb_asset(build_glb("car body", 300), "model.glb")
        self.assertEqual(partial["classification"], "partial_vehicle")
        interior = engine.classify_glb_asset(build_glb("dashboard seat", 40), "interior.glb")
        self.assertEqual(interior["classification"], "interior_only")
        component = engine.classify_glb_asset(build_glb("turbo", 1200), "turbo.glb")
        self.assertEqual(component["classification"], "individual_component")
        unverified = engine.classify_glb_asset(b"not a glb file", "broken.glb")
        self.assertEqual(unverified["classification"], "unverified")
        stored = [v for v in self.vehicles if v.get("glb")]
        if stored:
            path = ROOT / str(stored[0]["glb"]["file"])
            verdict = engine.classify_glb_asset(path.read_bytes(), str(stored[0]["model"]))
            self.assertEqual(verdict["classification"], "complete_vehicle")

    def test_the_mapping_audit_marks_production_vehicle_glbs(self) -> None:
        mapping = load(DATA / "mapping.json") or {}
        counts = mapping.get("counts") or {}
        entries = mapping.get("entries") or []
        matches = mapping.get("catalog_matches") or []
        for entry in entries:
            expected = "production_vehicle" if entry.get("catalog_vehicle") else "generic_vehicle"
            self.assertEqual(entry.get("asset_class"), expected, entry.get("vehicle_id"))
        self.assertEqual(counts.get("production_vehicle_glbs", 0), len(matches))
        self.assertEqual(counts.get("catalog_glb_records", 0), len(matches))
        self.assertEqual(counts.get("production_vehicle_glbs", 0) + counts.get("generic_vehicle_glbs", 0),
                         counts.get("glb_records", 0))
        for entry in matches:
            self.assertEqual(entry.get("vehicle_id") in
                             {v["vehicle_id"] for v in self.vehicles if v.get("glb")}, True)
            self.assertIn(entry["match"]["basis"],
                          {"catalog_identity", "source_name_brand_and_model_tokens"})


if __name__ == "__main__":
    unittest.main()
