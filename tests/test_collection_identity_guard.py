"""Regression test: an asset whose source name names another object must not be
recorded as a complete vehicle.

alebarzal/mi-passat is a Volkswagen Passat B8 app whose tools/passat-model/assets
folder ships mudkip.glb, a Mudkip plushie that sits in the boot. The repository
name matches the catalog vehicle and the licence statement is real, so the guard
is the source-name token: a non-vehicle token rejects the GLB for vehicle
identity.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "07_TOOLS_AND_CONVERSION" / "Collection"))
import collect_vehicles as collector  # noqa: E402


class CollectionIdentityGuardTest(unittest.TestCase):
    def test_the_mudkip_plushie_is_rejected_by_its_source_name(self) -> None:
        tokens = collector.hint_is_not_a_vehicle(
            "alebarzal/mi-passat/tools/passat-model/assets/mudkip.glb")
        self.assertIn("mudkip", tokens)

    def test_a_vehicle_model_is_not_rejected(self) -> None:
        for name in ("Toy_Car_Khronos/ToyCar.glb", "BMW/M3/E30/3d/bmw-m3-e30.glb",
                     "volkswagen-passat-b8.glb", "Rally_coupe_basalto_Kayquer.glb"):
            self.assertEqual(collector.hint_is_not_a_vehicle(name), [],
                             f"{name} was wrongly flagged as not a vehicle")

    def test_the_guard_covers_other_stuffed_objects(self) -> None:
        for token in ("mudkip", "plush", "peluche", "stuffed", "teddy"):
            self.assertIn(token, collector.NON_VEHICLE_TOKENS)
        self.assertNotIn("toy", collector.NON_VEHICLE_TOKENS,
                         "'toy' would reject the Khronos ToyCar vehicle sample")


if __name__ == "__main__":
    unittest.main()
