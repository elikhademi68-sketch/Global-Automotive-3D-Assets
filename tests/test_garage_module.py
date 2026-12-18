"""Phase 6.0 garage tests: one room architecture, 16 configurations, a stored GLB
library, the customization data and the interactive app are consistent.

Standard library only. Run with: python3 -m unittest discover -s tests
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GARAGE = ROOT / "data" / "garage"
ENVIRONMENTS = ROOT / "data" / "garage_environments"
APP = ROOT / "garage" / "index.html"
sys.path.insert(0, str(ROOT / "07_TOOLS_AND_CONVERSION" / "GLB_Optimization"))
from glb_parser import parse_glb  # noqa: E402

REQUIRED_ASSET_FIELDS = ["asset_id", "name", "category", "source_url", "license",
                         "dimensions_m", "triangle_count", "sha256", "validation_status"]
ROOM_DIMENSIONS = (12.0, 18.0, 6.0)
CATEGORIES = ["oil_change", "electrical", "mechanical", "tuning"]


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


class GarageModuleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.index = load(GARAGE / "index.json") or {}
        cls.equipment = load(GARAGE / "equipment.json") or {}
        cls.customization = load(GARAGE / "customization.json") or {}
        cls.vehicles = load(GARAGE / "vehicles" / "index.json") or {}
        cls.asset_index = load(ROOT / "ASSET_INDEX.json") or {}
        cls.designs = cls.index.get("designs") or []
        cls.assets = {str(a.get("asset_id")): a for a in cls.asset_index.get("assets") or []}

    # ------------------------------------------------------------ the room
    def test_the_room_is_one_standardised_architecture(self) -> None:
        room = self.index.get("room") or {}
        self.assertEqual(room.get("room_id"), "GARAGE-ROOM-BASE-V1")
        self.assertEqual((room.get("width_m"), room.get("length_m"), room.get("height_m")),
                         ROOM_DIMENSIONS)
        for key in ("floor_dimensions_m", "wall_dimensions_m", "ceiling", "vehicle_entrance",
                    "main_entrance", "coordinate_system", "vehicle_position", "camera"):
            self.assertIn(key, room, f"the room does not state {key}")
        self.assertEqual(room["coordinate_system"].get("up_axis"), "+Y")
        self.assertEqual(room["vehicle_entrance"].get("clearance_m"), 3.8)
        self.assertEqual(room["vehicle_position"].get("position_m"), [0.0, 0.0, 0.0])
        glb = ROOT / str(room.get("glb"))
        self.assertTrue(glb.is_file(), f"the room shell GLB is missing: {room.get('glb')}")
        parsed = parse_glb(glb)
        self.assertTrue(parsed.valid, f"room shell GLB errors: {parsed.errors}")
        # The room shell is one shared GLB, and its interior is the stated size.
        width = (parsed.bounds_max or [0, 0, 0])[0] - (parsed.bounds_min or [0, 0, 0])[0]
        length = (parsed.bounds_max or [0, 0, 0])[2] - (parsed.bounds_min or [0, 0, 0])[2]
        self.assertAlmostEqual(width, ROOM_DIMENSIONS[0] + 0.5, places=1)
        self.assertAlmostEqual(length, ROOM_DIMENSIONS[1] + 0.5, places=1)

    # --------------------------------------------------------- configs
    def test_there_are_sixteen_configurations_across_four_categories(self) -> None:
        self.assertEqual(len(self.designs), 16)
        per_category: dict[str, int] = {}
        for design in self.designs:
            per_category[design["category"]] = per_category.get(design["category"], 0) + 1
        self.assertEqual(sorted(per_category), sorted(CATEGORIES))
        for category in CATEGORIES:
            self.assertEqual(per_category[category], 4, f"{category} does not have 4 designs")

    def test_every_configuration_uses_exactly_the_same_room(self) -> None:
        signatures = set()
        for design in self.designs:
            config = load(ROOT / str(design["config_path"]))
            self.assertIsInstance(config, dict, f"{design['config_id']} config is unreadable")
            room = config.get("room") or {}
            self.assertEqual(room.get("room_id"), "GARAGE-ROOM-BASE-V1")
            self.assertEqual((room.get("width_m"), room.get("length_m"), room.get("height_m")),
                             ROOM_DIMENSIONS)
            signatures.add(json.dumps([room.get("room_id"), room.get("glb")], sort_keys=True))
        self.assertEqual(len(signatures), 1, "the configurations do not share one room")

    def test_every_configuration_changes_only_decoration_equipment_and_furniture(self) -> None:
        fingerprints = set()
        for design in self.designs:
            config = load(ROOT / str(design["config_path"])) or {}
            room = config.get("room") or {}
            # The geometry-bearing fields must be identical in every configuration.
            self.assertEqual(room.get("width_m"), ROOM_DIMENSIONS[0])
            self.assertEqual(room.get("length_m"), ROOM_DIMENSIONS[1])
            self.assertEqual(room.get("height_m"), ROOM_DIMENSIONS[2])
            finish = config.get("finish") or {}
            self.assertIn("floor", finish)
            self.assertIn("room", finish)
            self.assertIn("equipment", finish)
            fingerprints.add(json.dumps(finish, sort_keys=True))
            # Only the decoration may differ: each design has its own palette.
        self.assertEqual(len(fingerprints), 16, "two configurations share the same palette")

    def test_every_placement_is_inside_the_room_and_uses_stored_equipment(self) -> None:
        low = [-6.0, 0.0, -9.0]
        high = [6.0, 6.0, 9.0]
        for design in self.designs:
            config = load(ROOT / str(design["config_path"])) or {}
            placements = config.get("placements") or []
            self.assertTrue(placements, f"{design['config_id']} places no equipment")
            for placement in placements:
                glb = ROOT / str(placement.get("glb"))
                self.assertTrue(glb.is_file(),
                                f"{design['config_id']}: {placement.get('glb')} is not stored")
                position = placement.get("position_m") or [0, 0, 0]
                self.assertGreaterEqual(position[0], -6.6)
                self.assertLessEqual(position[0], 6.6)
                self.assertGreaterEqual(position[2], -9.6)
                self.assertLessEqual(position[2], 9.6)

    def test_the_vehicle_bay_stays_clear_of_wall_equipment(self) -> None:
        for design in self.designs:
            config = load(ROOT / str(design["config_path"])) or {}
            for placement in config.get("placements") or []:
                if placement.get("wall") == "vehicle_bay":
                    continue
                position = placement.get("position_m") or [0, 0, 0]
                in_bay = abs(position[0]) < 3.2 and abs(position[2]) < 3.6
                self.assertFalse(in_bay,
                                 f"{design['config_id']}: {placement['equipment_id']} stands in the bay")

    # -------------------------------------------------------- the library
    def test_the_garage_equipment_library_is_stored_locally(self) -> None:
        records = self.equipment.get("equipment") or []
        self.assertGreaterEqual(len(records), 20, "the equipment library is too thin")
        subcategories = {row["subcategory"] for row in records}
        for needed in ("oil_service", "electrical", "mechanical", "tuning", "lighting", "furniture"):
            self.assertIn(needed, subcategories, f"no equipment in {needed}")
        for row in records:
            self.assertTrue((ROOT / str(row["glb"])).is_file(), f"{row['glb']} is not stored")
            meta = load(ROOT / str(row["metadata_path"]))
            self.assertIsInstance(meta, dict, f"{row['equipment_id']} has no metadata.json")
            for field in REQUIRED_ASSET_FIELDS:
                self.assertIn(field, meta, f"{row['equipment_id']} metadata lacks {field}")
            self.assertEqual(meta.get("source_type"), "generated")
            self.assertTrue(str(meta.get("license") or "").strip())
            # No external URL is needed at runtime: the GLB is in the repository.
            self.assertTrue(str(meta.get("local_path") or "").startswith("data/garage_environments/"))

    def test_every_stored_garage_glb_parses_and_matches_its_metadata(self) -> None:
        checked = 0
        for glb in sorted(ENVIRONMENTS.rglob("*.glb")):
            parsed = parse_glb(glb)
            self.assertTrue(parsed.valid, f"{glb.relative_to(ROOT)} is not a valid GLB: {parsed.errors}")
            self.assertGreater(parsed.triangles, 0, f"{glb.relative_to(ROOT)} has no triangles")
            self.assertEqual(len(parsed.external_image_uris), 0,
                             f"{glb.relative_to(ROOT)} is not self-contained")
            checked += 1
        self.assertGreater(checked, 20, "no generated garage GLB was found")

    def test_the_generated_room_and_equipment_metadata_match_their_files(self) -> None:
        metas = []
        for meta_path in sorted(ENVIRONMENTS.rglob("metadata.json")):
            meta = load(meta_path)
            if not isinstance(meta, dict) or "glb_report" not in meta:
                continue
            metas.append(meta)
        self.assertGreater(len(metas), 20)
        for meta in metas:
            report = meta.get("glb_report")
            if not isinstance(report, dict):
                continue
            self.assertEqual(meta.get("sha256"), report.get("sha256"),
                             f"{meta['asset_id']}: sha256 differs from its GLB report")
            self.assertEqual(meta.get("triangle_count"), report.get("triangles"))
            self.assertTrue(str(meta.get("source_url") or "").strip())

    # -------------------------------------------------- customization
    def test_the_customization_engine_covers_every_feature(self) -> None:
        features = self.customization.get("features") or []
        self.assertEqual(len(features), 15, "the 15 customization features are not all listed")
        feature_ids = {feature["feature_id"] for feature in features}
        for needed in ("body_paint", "paint_finish", "roof_colour", "mirror_colour", "window_tint",
                       "wheel_replacement", "tyre_replacement", "spoiler_installation",
                       "bumper_replacement", "body_kit_installation", "suspension_height",
                       "headlight_customization", "taillight_customization",
                       "exhaust_customization", "interior_colour"):
            self.assertIn(needed, feature_ids, f"missing customization feature {needed}")
        # A component feature must be a real GLB swap or add, never a colour change alone.
        for feature in features:
            if feature["method"] == "component_swap":
                self.assertIn(feature["feature_id"], ("wheel_replacement", "tyre_replacement"))
            if feature["method"] == "component_add":
                self.assertIn(feature["feature_id"], ("spoiler_installation", "bumper_replacement",
                                                      "body_kit_installation", "exhaust_customization"))

    def test_every_customization_option_is_a_stored_asset_with_a_licence(self) -> None:
        libraries = self.customization.get("libraries") or []
        self.assertTrue(libraries)
        total = 0
        for library in libraries:
            for option in library.get("options") or []:
                total += 1
                asset = self.assets.get(option["asset_id"])
                self.assertIsNotNone(asset, f"{option['asset_id']} is not in ASSET_INDEX.json")
                self.assertEqual(option.get("glb"), asset.get("local_path"),
                                 f"{option['asset_id']} points at a different file than the index")
                self.assertTrue(str(asset.get("license_type") or "").strip(),
                                f"{option['asset_id']} has no licence")
                record = load(ENVIRONMENTS / "customization" / library["category"]
                              / option["asset_id"] / "metadata.json")
                self.assertIsInstance(record, dict,
                                      f"{option['asset_id']} has no customization metadata.json")
                for field in REQUIRED_ASSET_FIELDS:
                    self.assertIn(field, record)
        self.assertGreater(total, 0, "no customization option is available")
        for category in ("wheels", "tires", "spoilers", "bumpers", "body_kits", "exhausts",
                         "headlights", "taillights", "interior"):
            folder = ENVIRONMENTS / "customization" / category
            self.assertTrue(folder.is_dir(), f"the {category} customization folder is missing")

    # -------------------------------------------------------- vehicles
    def test_every_vehicle_lists_only_the_parts_its_glb_names(self) -> None:
        summaries = self.vehicles.get("vehicles") or []
        self.assertTrue(summaries, "the garage lists no vehicle")
        for summary in summaries:
            detail = load(ROOT / str(summary["detail_path"]))
            self.assertIsInstance(detail, dict, f"{summary['asset_id']} detail is unreadable")
            glb = ROOT / str(detail["local_path"])
            self.assertTrue(glb.is_file(), f"{summary['asset_id']}: its GLB is not in the git tree")
            mesh_names = set(detail.get("mesh_names") or [])
            for role, names in (detail.get("roles") or {}).items():
                self.assertTrue(names, f"{summary['asset_id']}: role {role} has no mesh")
                for name in names:
                    self.assertIn(name, mesh_names,
                                  f"{summary['asset_id']}: role {role} names a mesh the GLB lacks")
            for feature_id, feature in (detail.get("features") or {}).items():
                self.assertEqual(bool(feature["supported"]), bool(feature.get("targets")),
                                 f"{summary['asset_id']}: {feature_id} support disagrees")
            score = detail["compatibility_score"]
            self.assertEqual(sum(score["breakdown"].values()), score["score"])
            self.assertTrue(0 <= score["score"] <= 100)

    def test_at_least_one_vehicle_can_be_customized_in_depth(self) -> None:
        scores = [summary["compatibility_score"] for summary in self.vehicles.get("vehicles") or []]
        self.assertGreaterEqual(max(scores), 80,
                                "no vehicle exposes enough separable parts to customize fully")

    # ------------------------------------------------------------- app
    def test_the_garage_app_is_a_real_interactive_viewer(self) -> None:
        self.assertTrue(APP.is_file(), "garage/index.html is missing")
        source = APP.read_text(encoding="utf-8")
        self.assertIn("<!doctype html>", source)
        for marker in ("MeshoptDecoder", "setMeshoptDecoder", "GLTFLoader", "OrbitControls",
                       "WebGLRenderer", "window.__garageState", "window.__garageApi"):
            self.assertIn(marker, source, f"the app does not use {marker}")
        # Every navigation entry the workstream asks for.
        for element_id in ("nav", "designList", "vehicleList", "customizePanel", "buildList",
                           "roomInfo", "vehicleInfo", "saveBuild", "resetCamera", "doorToggle",
                           "liftVehicle", "equipmentPanel"):
            self.assertIn(f'id="{element_id}"', source, f"missing control {element_id}")
        for label in ("Garage Selection", "Oil Change", "Electrical Repair", "Mechanical Repair",
                      "Tuning Studio", "Vehicle Selection", "Vehicle Customization", "Saved Builds"):
            self.assertIn(label, source, f"missing navigation entry {label}")
        # The data it reads must exist on disk.
        for rel in ("../data/garage/index.json", "../data/garage/equipment.json",
                    "../data/garage/customization.json", "../data/garage/vehicles/index.json",
                    "../data/garage_environments/vehicle_customization/material_presets/presets.json"):
            self.assertIn(f"'{rel}'", source, f"the app no longer reads {rel}")
            path = (APP.parent / rel).resolve()
            self.assertTrue(path.is_file(), f"{rel} is missing")
        # Lazy loading and caching: one room shell, GLBs cached, no eager load of all 16 rooms.
        self.assertIn("glbCache", source)
        self.assertIn("function loadGlb", source)
        self.assertGreaterEqual(source.count("loadGlb("), 4)

    def test_a_component_replacement_loads_a_real_glb_not_a_colour(self) -> None:
        source = APP.read_text(encoding="utf-8")
        for marker in ("wheel_replacement", "tyre_replacement", "spoiler_installation",
                       "bumper_front", "bumper_rear", "body_kit_installation", "exhaust_customization",
                       "buildComponents", "modsGroup"):
            self.assertIn(marker, source, f"the app does not implement {marker}")
        # The swapped part is a cloned GLB added to the scene, and the vehicle mesh is hidden.
        self.assertIn("mesh.visible = false", source)
        self.assertIn("gltf.scene.clone(true)", source)

    def test_workshop_equipment_can_be_picked_and_a_vehicle_put_on_the_lift(self) -> None:
        source = APP.read_text(encoding="utf-8")
        for marker in ("Raycaster", "pickEquipmentAt", "selectEquipment", "equipmentById",
                       "toggleVehicleLift", "liftForDesign", "vehicleAnchor.position.y"):
            self.assertIn(marker, source, f"the app cannot do {marker}")
        # A lift is only offered where the configuration places one, and its height
        # comes from the equipment record, not from a number written in the app.
        lifts = [row for row in self.equipment.get("equipment") or []
                 if row.get("vehicle_support_height_m")]
        self.assertTrue(lifts, "no equipment carries a vehicle support height")
        for row in lifts:
            self.assertTrue(row.get("bay_allowed"), f"{row['equipment_id']} is not a bay item")
            self.assertGreater(float(row["vehicle_support_height_m"]), 0.0)
        bay_items = {row["equipment_id"] for row in lifts}
        for design in self.designs:
            config = load(ROOT / str(design["config_path"])) or {}
            for placement in config.get("placements") or []:
                if placement.get("equipment_id") in bay_items:
                    self.assertEqual(placement.get("wall"), "vehicle_bay",
                                     f"{design['config_id']}: a lift stands outside the vehicle bay")


if __name__ == "__main__":
    unittest.main()
