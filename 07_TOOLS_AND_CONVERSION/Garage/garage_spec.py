"""Phase 6.0 garage specification: one room architecture, 16 configurations.

This module is the single source of truth for the interactive garage:

  * ``ROOM``         the one standardised room (12 m x 18 m x 6 m, Y-up, origin on
                     the floor at the room centre, vehicle nose toward the front
                     wall). Every configuration uses exactly this geometry.
  * ``MATERIALS``    the material roles a generated garage GLB uses. A
                     configuration swaps the colour of a role at runtime; the
                     geometry never changes.
  * ``EQUIPMENT``    the garage equipment library: workshop equipment, service
                     equipment, lighting fixtures and furniture, each described
                     as boxes and cylinders so ``generate_garage_glbs.py`` can
                     write a real, complete GLB for it.
  * ``DESIGNS``      the 16 garage configurations: 4 categories (oil change,
                     automotive electrical, mechanical repair, tuning) x 4
                     interior designs. Only the decoration, materials, colours,
                     furniture and equipment differ; the room geometry is the
                     same object in every one.

Nothing here claims to be a photograph, a scan or an OEM drawing. The geometry
is modelled in this repository by ``generate_garage_glbs.py`` and every asset
record says so (``source_type: generated``, accuracy class D).
"""
from __future__ import annotations

from typing import Any

# --------------------------------------------------------------------------- room
# Interior spans x in [-6, 6], z in [-9, 9], y in [0, 6]. Walls, floor and
# ceiling sit outside the interior surface, so the interior size is exact.
ROOM_WIDTH_M = 12.0
ROOM_LENGTH_M = 18.0
ROOM_HEIGHT_M = 6.0
FLOOR_THICKNESS_M = 0.15
WALL_THICKNESS_M = 0.25
CEILING_THICKNESS_M = 0.20

# The vehicle entrance is cut into the front wall (z = -9), the main entrance
# into the right wall (x = +6). Both are cut out of the wall boxes, so the
# openings are real holes in the shell geometry, not decals.
VEHICLE_DOOR_WIDTH_M = 4.4
VEHICLE_DOOR_HEIGHT_M = 3.8
MAIN_DOOR_WIDTH_M = 1.2
MAIN_DOOR_HEIGHT_M = 2.2
MAIN_DOOR_CENTRE_Z_M = 5.5

# Two-tone walls: everything below this height is the lower band.
WALL_BAND_HEIGHT_M = 2.4

CEILING_BEAMS_Z_M = [-7.5, -4.5, -1.5, 1.5, 4.5, 7.5]
CEILING_BEAM_HEIGHT_M = 0.35
CEILING_BEAM_WIDTH_M = 0.3
CEILING_UNDERSIDE_M = ROOM_HEIGHT_M - CEILING_BEAM_HEIGHT_M

ROOM: dict[str, Any] = {
    "room_id": "GARAGE-ROOM-BASE-V1",
    "asset_id": "G3D-GARAGE-ROOM-BASE-V1",
    "name": "Standardised garage room shell (12 x 18 x 6 m)",
    "width_m": ROOM_WIDTH_M,
    "length_m": ROOM_LENGTH_M,
    "height_m": ROOM_HEIGHT_M,
    "floor_dimensions_m": {"width_m": ROOM_WIDTH_M, "length_m": ROOM_LENGTH_M,
                           "thickness_m": FLOOR_THICKNESS_M},
    "wall_dimensions_m": {"thickness_m": WALL_THICKNESS_M,
                          "lower_band_height_m": WALL_BAND_HEIGHT_M,
                          "upper_band_height_m": ROOM_HEIGHT_M - WALL_BAND_HEIGHT_M},
    "ceiling": {"height_m": ROOM_HEIGHT_M, "thickness_m": CEILING_THICKNESS_M,
                "beam_underside_m": CEILING_UNDERSIDE_M,
                "beam_positions_z_m": CEILING_BEAMS_Z_M},
    "interior_bounds_m": {"min": [-ROOM_WIDTH_M / 2, 0.0, -ROOM_LENGTH_M / 2],
                          "max": [ROOM_WIDTH_M / 2, ROOM_HEIGHT_M, ROOM_LENGTH_M / 2]},
    "vehicle_entrance": {
        "wall": "front",
        "centre_m": [0.0, 0.0, -ROOM_LENGTH_M / 2],
        "width_m": VEHICLE_DOOR_WIDTH_M,
        "height_m": VEHICLE_DOOR_HEIGHT_M,
        "clearance_m": VEHICLE_DOOR_HEIGHT_M,
        "clearance_note": "The opening is 4.4 m wide and 3.8 m high and the wall above it starts at "
                          "3.8 m, so a vehicle up to 3.8 m tall drives in without clipping.",
    },
    "main_entrance": {
        "wall": "right",
        "centre_m": [ROOM_WIDTH_M / 2, 0.0, MAIN_DOOR_CENTRE_Z_M],
        "width_m": MAIN_DOOR_WIDTH_M,
        "height_m": MAIN_DOOR_HEIGHT_M,
        "clearance_m": MAIN_DOOR_HEIGHT_M,
    },
    "coordinate_system": {
        "units": "metres",
        "up_axis": "+Y",
        "vehicle_forward_axis": "-Z",
        "handedness": "right-handed (glTF 2.0)",
        "origin": "floor centre of the room; the vehicle sits at the origin",
    },
    "vehicle_position": {
        "position_m": [0.0, 0.0, 0.0],
        "heading_deg": 0.0,
        "note": "The vehicle is placed with its origin on the floor at the room origin and its nose "
                "toward the vehicle entrance on the front wall. Every configuration uses this point.",
    },
    "vehicle_bay": {"min": [-3.2, 0.0, -3.6], "max": [3.2, ROOM_HEIGHT_M, 3.6],
                    "note": "Equipment marked bay_allowed (lifts, jacks, a drain unit, the dyno rollers) "
                            "may stand in the bay; everything else stands against a wall."},
    "camera": {
        # The camera starts inside the room (the shell has an opaque ceiling and
        # closed walls), looking diagonally at the vehicle bay.
        "position_m": [5.4, 3.6, 8.4],
        "target_m": [0.0, 1.2, 0.0],
        "fov_deg": 45,
        "near_m": 0.05,
        "far_m": 120.0,
        "min_distance_m": 2.5,
        "max_distance_m": 28.0,
    },
    "floor_grid_m": 3.0,
    "wall_slots": {
        # Wall anchor surface and the slot coordinates along it. A placement is
        # positioned so the item's back touches the wall and its front faces the
        # room (rotation_y in degrees; an equipment model faces +Z in its own file).
        "back": {"wall_plane_z_m": ROOM_LENGTH_M / 2, "rotation_deg": 180.0,
                 "slots_x_m": [-4.6, -2.3, 0.0, 2.3, 4.6]},
        "left": {"wall_plane_x_m": -ROOM_WIDTH_M / 2, "rotation_deg": 90.0,
                 "slots_z_m": [-7.2, -4.6, -2.0, 2.0, 4.6, 7.2]},
        "right": {"wall_plane_x_m": ROOM_WIDTH_M / 2, "rotation_deg": -90.0,
                  "slots_z_m": [-7.2, -4.6, -2.0, 0.6, 3.2, 7.6]},
        "front": {"wall_plane_z_m": -ROOM_LENGTH_M / 2, "rotation_deg": 0.0,
                  "slots_x_m": [-4.6, 4.6]},
    },
    "ceiling_light_positions_m": [[-3.2, CEILING_UNDERSIDE_M, -6.0], [3.2, CEILING_UNDERSIDE_M, -6.0],
                                  [-3.2, CEILING_UNDERSIDE_M, 0.0], [3.2, CEILING_UNDERSIDE_M, 0.0],
                                  [-3.2, CEILING_UNDERSIDE_M, 6.0], [3.2, CEILING_UNDERSIDE_M, 6.0]],
    "license": "CC0-1.0",
    "source_type": "generated",
    "source_url": "07_TOOLS_AND_CONVERSION/Garage/generate_garage_glbs.py",
}

# ----------------------------------------------------------------------- materials
# Material roles used by every generated garage GLB. The base colour here is the
# neutral default written into the GLB; a configuration overrides it at runtime
# (the garage app sets the colour of the GLB material of that role).
MATERIALS: dict[str, dict[str, Any]] = {
    "steel": {"baseColorFactor": [0.33, 0.35, 0.38, 1.0], "metallic": 0.85, "roughness": 0.42},
    "accent": {"baseColorFactor": [0.70, 0.17, 0.10, 1.0], "metallic": 0.25, "roughness": 0.5},
    "panel": {"baseColorFactor": [0.19, 0.21, 0.24, 1.0], "metallic": 0.1, "roughness": 0.65},
    "rubber": {"baseColorFactor": [0.045, 0.045, 0.05, 1.0], "metallic": 0.0, "roughness": 0.9},
    "led": {"baseColorFactor": [0.90, 0.94, 1.0, 1.0], "metallic": 0.0, "roughness": 0.3,
            "emissive": [0.80, 0.90, 1.0]},
    "glass": {"baseColorFactor": [0.56, 0.70, 0.80, 0.38], "metallic": 0.0, "roughness": 0.08,
              "alpha": 0.38},
    "screen": {"baseColorFactor": [0.05, 0.08, 0.12, 1.0], "metallic": 0.0, "roughness": 0.2,
               "emissive": [0.04, 0.10, 0.18]},
    "floor": {"baseColorFactor": [0.23, 0.25, 0.28, 1.0], "metallic": 0.05, "roughness": 0.45},
    "wall_lower": {"baseColorFactor": [0.16, 0.19, 0.22, 1.0], "metallic": 0.0, "roughness": 0.7},
    "wall_upper": {"baseColorFactor": [0.72, 0.75, 0.78, 1.0], "metallic": 0.0, "roughness": 0.75},
    "ceiling": {"baseColorFactor": [0.14, 0.16, 0.19, 1.0], "metallic": 0.0, "roughness": 0.85},
    "trim": {"baseColorFactor": [0.22, 0.24, 0.27, 1.0], "metallic": 0.55, "roughness": 0.5},
    "door": {"baseColorFactor": [0.24, 0.27, 0.31, 1.0], "metallic": 0.45, "roughness": 0.5},
}

# Material roles a configuration may recolour, per GLB family.
ROOM_TINT_ROLES = ["floor", "wall_lower", "wall_upper", "ceiling", "trim", "door"]
EQUIPMENT_TINT_ROLES = ["steel", "accent", "panel", "rubber", "led", "glass", "screen", "trim"]


# ------------------------------------------------------------------------ geometry
def box(name: str, mat: str, size: tuple[float, float, float],
        pos: tuple[float, float, float]) -> dict[str, Any]:
    """A box part: ``size`` is the full extent on x, y and z; ``pos`` is its centre."""
    return {"name": name, "mat": mat, "shape": "box", "size": [float(v) for v in size],
            "pos": [float(v) for v in pos]}


def cyl(name: str, mat: str, radius: float, height: float,
        pos: tuple[float, float, float], axis: str = "y",
        segments: int = 20) -> dict[str, Any]:
    """A capped cylinder part. ``axis`` is the axis the cylinder runs along."""
    return {"name": name, "mat": mat, "shape": "cyl", "radius": float(radius),
            "height": float(height), "pos": [float(v) for v in pos], "axis": axis,
            "segments": int(segments)}


def part_extent(part: dict[str, Any]) -> list[float]:
    """Half-extent of one part on x, y and z, in its own coordinates."""
    if part["shape"] == "box":
        return [part["size"][0] / 2, part["size"][1] / 2, part["size"][2] / 2]
    half_height = part["height"] / 2
    axis = part.get("axis", "y")
    if axis == "x":
        return [half_height, part["radius"], part["radius"]]
    if axis == "z":
        return [part["radius"], part["radius"], half_height]
    return [part["radius"], half_height, part["radius"]]


def parts_bounds(parts: list[dict[str, Any]]) -> tuple[list[float], list[float]]:
    """Axis-aligned bounds of a part list, in the asset's own coordinates."""
    if not parts:
        return [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
    low = [float("inf")] * 3
    high = [float("-inf")] * 3
    for part in parts:
        extent = part_extent(part)
        for axis in range(3):
            centre = part["pos"][axis]
            low[axis] = min(low[axis], centre - extent[axis])
            high[axis] = max(high[axis], centre + extent[axis])
    return [round(v, 4) for v in low], [round(v, 4) for v in high]


def parts_dimensions(parts: list[dict[str, Any]]) -> list[float]:
    low, high = parts_bounds(parts)
    return [round(high[i] - low[i], 4) for i in range(3)]


# ------------------------------------------------------------------- room geometry
def room_shell_parts() -> list[dict[str, Any]]:
    """The standardised room shell as parts. One object, shared by all 16 designs."""
    t = WALL_THICKNESS_M
    half_width = ROOM_WIDTH_M / 2
    half_length = ROOM_LENGTH_M / 2
    band = WALL_BAND_HEIGHT_M
    upper_height = ROOM_HEIGHT_M - band
    door_half = VEHICLE_DOOR_WIDTH_M / 2
    parts: list[dict[str, Any]] = [
        box("Floor", "floor", (ROOM_WIDTH_M + 2 * t, FLOOR_THICKNESS_M, ROOM_LENGTH_M + 2 * t),
            (0.0, -FLOOR_THICKNESS_M / 2, 0.0)),
        box("Ceiling", "ceiling", (ROOM_WIDTH_M, CEILING_THICKNESS_M, ROOM_LENGTH_M),
            (0.0, ROOM_HEIGHT_M + CEILING_THICKNESS_M / 2, 0.0)),
    ]
    for index, z in enumerate(CEILING_BEAMS_Z_M, start=1):
        parts.append(box(f"Ceiling_Beam_{index}", "trim",
                         (ROOM_WIDTH_M - 0.4, CEILING_BEAM_HEIGHT_M, CEILING_BEAM_WIDTH_M),
                         (0.0, ROOM_HEIGHT_M - CEILING_BEAM_HEIGHT_M / 2, z)))

    # Back wall (z = +9): full, two bands.
    parts.append(box("Wall_Back_Lower", "wall_lower", (ROOM_WIDTH_M, band, t),
                     (0.0, band / 2, half_length + t / 2)))
    parts.append(box("Wall_Back_Upper", "wall_upper", (ROOM_WIDTH_M, upper_height, t),
                     (0.0, band + upper_height / 2, half_length + t / 2)))

    # Front wall (z = -9): cut around the vehicle entrance.
    side_width = half_width - door_half
    side_centre = door_half + side_width / 2
    for label, sign in (("Left", -1.0), ("Right", 1.0)):
        parts.append(box(f"Wall_Front_Lower_{label}", "wall_lower", (side_width, band, t),
                         (sign * side_centre, band / 2, -half_length - t / 2)))
        parts.append(box(f"Wall_Front_Upper_{label}", "wall_upper", (side_width, upper_height, t),
                         (sign * side_centre, band + upper_height / 2, -half_length - t / 2)))
    lintel_height = ROOM_HEIGHT_M - VEHICLE_DOOR_HEIGHT_M
    parts.append(box("Wall_Front_Lintel", "wall_upper",
                     (VEHICLE_DOOR_WIDTH_M, lintel_height, t),
                     (0.0, VEHICLE_DOOR_HEIGHT_M + lintel_height / 2, -half_length - t / 2)))
    parts.append(box("Vehicle_Door_Jamb_Left", "trim", (0.12, VEHICLE_DOOR_HEIGHT_M, 0.36),
                     (-door_half - 0.06, VEHICLE_DOOR_HEIGHT_M / 2, -half_length - 0.05)))
    parts.append(box("Vehicle_Door_Jamb_Right", "trim", (0.12, VEHICLE_DOOR_HEIGHT_M, 0.36),
                     (door_half + 0.06, VEHICLE_DOOR_HEIGHT_M / 2, -half_length - 0.05)))
    parts.append(box("Vehicle_Door_Head", "trim", (VEHICLE_DOOR_WIDTH_M + 0.24, 0.12, 0.36),
                     (0.0, VEHICLE_DOOR_HEIGHT_M + 0.06, -half_length - 0.05)))
    parts.append(box("Vehicle_Door_Shutter", "door", (VEHICLE_DOOR_WIDTH_M, VEHICLE_DOOR_HEIGHT_M, 0.10),
                     (0.0, VEHICLE_DOOR_HEIGHT_M / 2, -half_length + 0.04)))

    # Left wall (x = -6): full, two bands.
    wall_length = ROOM_LENGTH_M + 2 * t
    parts.append(box("Wall_Left_Lower", "wall_lower", (t, band, wall_length),
                     (-half_width - t / 2, band / 2, 0.0)))
    parts.append(box("Wall_Left_Upper", "wall_upper", (t, upper_height, wall_length),
                     (-half_width - t / 2, band + upper_height / 2, 0.0)))

    # Right wall (x = +6): cut around the main entrance at z = 5.5.
    door_z_min = MAIN_DOOR_CENTRE_Z_M - MAIN_DOOR_WIDTH_M / 2
    door_z_max = MAIN_DOOR_CENTRE_Z_M + MAIN_DOOR_WIDTH_M / 2
    segment_a_min = -half_length - t
    segment_a_max = door_z_min
    segment_a_length = segment_a_max - segment_a_min
    segment_a_centre = (segment_a_min + segment_a_max) / 2
    segment_b_min = door_z_max
    segment_b_max = half_length + t
    segment_b_length = segment_b_max - segment_b_min
    segment_b_centre = (segment_b_min + segment_b_max) / 2
    for label, length, centre in (("A", segment_a_length, segment_a_centre),
                                  ("B", segment_b_length, segment_b_centre)):
        parts.append(box(f"Wall_Right_Lower_{label}", "wall_lower", (t, band, length),
                         (half_width + t / 2, band / 2, centre)))
        parts.append(box(f"Wall_Right_Upper_{label}", "wall_upper", (t, upper_height, length),
                         (half_width + t / 2, band + upper_height / 2, centre)))
    main_lintel_height = ROOM_HEIGHT_M - MAIN_DOOR_HEIGHT_M
    parts.append(box("Wall_Right_Lintel", "wall_upper",
                     (t, main_lintel_height, MAIN_DOOR_WIDTH_M),
                     (half_width + t / 2, MAIN_DOOR_HEIGHT_M + main_lintel_height / 2,
                      MAIN_DOOR_CENTRE_Z_M)))
    parts.append(box("Main_Door_Jamb_Front", "trim", (0.36, MAIN_DOOR_HEIGHT_M, 0.10),
                     (half_width + 0.05, MAIN_DOOR_HEIGHT_M / 2, door_z_min - 0.05)))
    parts.append(box("Main_Door_Jamb_Rear", "trim", (0.36, MAIN_DOOR_HEIGHT_M, 0.10),
                     (half_width + 0.05, MAIN_DOOR_HEIGHT_M / 2, door_z_max + 0.05)))
    parts.append(box("Main_Door_Leaf", "door", (0.08, MAIN_DOOR_HEIGHT_M, MAIN_DOOR_WIDTH_M),
                     (half_width + 0.04, MAIN_DOOR_HEIGHT_M / 2, MAIN_DOOR_CENTRE_Z_M)))
    return parts


def _equipment(asset_id: str, name: str, category: str, parts: list[dict[str, Any]],
               bay_allowed: bool = False, note: str = "",
               vehicle_support_height_m: float | None = None) -> dict[str, Any]:
    low, high = parts_bounds(parts)
    dimensions = [round(high[i] - low[i], 4) for i in range(3)]
    return {
        "equipment_id": asset_id,
        "asset_id": asset_id,
        "name": name,
        "category": "garage_equipment",
        "subcategory": category,
        "bay_allowed": bay_allowed,
        "dimensions_m": {"x": dimensions[0], "y": dimensions[1], "z": dimensions[2]},
        "footprint_m": {"width_x": dimensions[0], "depth_z": dimensions[2]},
        "bounds_min_m": low,
        "bounds_max_m": high,
        "note": note,
        "vehicle_support_height_m": vehicle_support_height_m,
        "parts": parts,
    }


# ------------------------------------------------------------- equipment library
# Every item is generated by 07_TOOLS_AND_CONVERSION/Garage/generate_garage_glbs.py
# from these parts. The front of an item faces +Z in its own coordinates; a wall
# placement rotates it to face the room.
EQUIPMENT: dict[str, dict[str, Any]] = {}


def _add(entry: dict[str, Any]) -> None:
    EQUIPMENT[entry["equipment_id"]] = entry


# --- oil service -------------------------------------------------------------
_add(_equipment("oil_drain_unit", "Mobile oil drain unit", "oil_service", [
    box("Castor_FL", "rubber", (0.14, 0.12, 0.14), (-0.28, 0.06, 0.40)),
    box("Castor_FR", "rubber", (0.14, 0.12, 0.14), (0.28, 0.06, 0.40)),
    box("Castor_RL", "rubber", (0.14, 0.12, 0.14), (-0.28, 0.06, -0.40)),
    box("Castor_RR", "rubber", (0.14, 0.12, 0.14), (0.28, 0.06, -0.40)),
    box("Deck", "steel", (0.74, 0.08, 1.00), (0.0, 0.18, 0.0)),
    cyl("Tank", "panel", 0.26, 0.62, (0.0, 0.53, 0.10)),
    cyl("Funnel", "accent", 0.30, 0.12, (0.0, 0.90, -0.26)),
    box("Handle", "steel", (0.05, 0.46, 0.05), (0.30, 0.96, 0.34)),
], bay_allowed=True,
    note="Rolls under the vehicle for a drain or parks beside the lift. The tank holds the drained "
         "oil and the funnel catches the sump stream."))

_add(_equipment("low_rise_scissor_lift", "Low-rise scissor lift", "oil_service", [
    box("Base_Frame", "steel", (1.90, 0.10, 2.60), (0.0, 0.05, 0.0)),
    box("Scissor_Lower", "steel", (1.60, 0.08, 0.40), (0.0, 0.16, 0.90)),
    box("Scissor_Upper", "steel", (1.60, 0.08, 0.40), (0.0, 0.16, -0.90)),
    box("Platform", "accent", (1.90, 0.12, 2.20), (0.0, 0.42, 0.0)),
    box("Ramp_Front", "panel", (1.40, 0.06, 0.40), (0.0, 0.36, 1.40)),
    box("Ramp_Rear", "panel", (1.40, 0.06, 0.40), (0.0, 0.36, -1.40)),
    box("Control_Post", "panel", (0.18, 1.05, 0.18), (1.10, 0.52, 1.10)),
    box("Control_Panel", "screen", (0.22, 0.16, 0.06), (1.10, 1.02, 1.02)),
], bay_allowed=True,
    note="Raises a vehicle about 0.5 m for an oil change; the platform sits inside the vehicle bay.",
    vehicle_support_height_m=0.48))

_add(_equipment("oil_storage_tank", "Oil storage tank on a spill bund", "oil_service", [
    box("Bund_Base", "panel", (0.90, 0.14, 0.90), (0.0, 0.07, 0.0)),
    box("Bund_Wall_Left", "panel", (0.08, 0.34, 0.90), (-0.41, 0.20, 0.0)),
    box("Bund_Wall_Right", "panel", (0.08, 0.34, 0.90), (0.41, 0.20, 0.0)),
    cyl("Tank_Body", "accent", 0.34, 1.10, (0.0, 0.70, 0.0)),
    cyl("Tank_Lid", "steel", 0.36, 0.08, (0.0, 1.30, 0.0)),
    box("Valve", "steel", (0.10, 0.26, 0.10), (0.0, 0.42, 0.36)),
], note="Oil drum standing in a spill bund with a drain valve at the front."))

_add(_equipment("oil_dispensing_station", "Oil dispensing station", "oil_service", [
    box("Cabinet", "panel", (0.70, 1.30, 0.60), (0.0, 0.65, 0.0)),
    box("Cabinet_Door", "steel", (0.62, 1.06, 0.05), (0.0, 0.70, 0.32)),
    box("Meter_Head", "screen", (0.30, 0.18, 0.06), (0.0, 1.20, 0.34)),
    cyl("Hose_Reel", "steel", 0.22, 0.16, (0.52, 1.10, 0.10), axis="x"),
    box("Hose_Drop", "rubber", (0.06, 0.90, 0.06), (0.52, 0.62, 0.18)),
    box("Nozzle", "accent", (0.10, 0.22, 0.10), (0.52, 0.20, 0.18)),
], note="Dispensing cabinet with a hose reel and a metered nozzle."))

_add(_equipment("oil_filter_rack", "Oil filter tool rack", "oil_service", [
    box("Base", "panel", (1.00, 0.12, 0.50), (0.0, 0.06, 0.0)),
    box("Back_Board", "panel", (1.00, 1.10, 0.08), (0.0, 0.67, -0.21)),
    box("Shelf_Lower", "steel", (0.94, 0.06, 0.44), (0.0, 0.42, 0.0)),
    box("Shelf_Upper", "steel", (0.94, 0.06, 0.44), (0.0, 0.86, 0.0)),
    cyl("Filter_1", "accent", 0.075, 0.18, (-0.28, 0.54, 0.0)),
    cyl("Filter_2", "accent", 0.075, 0.18, (0.0, 0.54, 0.0)),
    cyl("Filter_3", "accent", 0.075, 0.18, (0.28, 0.54, 0.0)),
    cyl("Filter_Wrench", "steel", 0.09, 0.30, (-0.20, 0.98, 0.0), axis="x"),
], note="Holds oil filters by size and the strap wrench: an oil filter tool stand."))

_add(_equipment("storage_cabinet", "Storage cabinet", "oil_service", [
    box("Body", "panel", (0.90, 1.90, 0.45), (0.0, 0.95, 0.0)),
    box("Door_Left", "steel", (0.43, 1.80, 0.04), (-0.22, 0.95, 0.24)),
    box("Door_Right", "steel", (0.43, 1.80, 0.04), (0.22, 0.95, 0.24)),
    box("Handle_Left", "accent", (0.03, 0.22, 0.03), (-0.05, 0.95, 0.28)),
    box("Handle_Right", "accent", (0.03, 0.22, 0.03), (0.05, 0.95, 0.28)),
    box("Plinth", "rubber", (0.86, 0.08, 0.42), (0.0, 0.04, 0.0)),
], note="Tall storage cabinet for fluids and service consumables."))

# --- automotive electrical --------------------------------------------------
_add(_equipment("diagnostic_scanner", "Diagnostic scanner on a cart", "electrical", [
    box("Cart_Top", "panel", (0.70, 0.06, 0.50), (0.0, 0.86, 0.0)),
    box("Cart_Drawer", "steel", (0.64, 0.22, 0.44), (0.0, 0.66, 0.0)),
    box("Cart_Shelf", "panel", (0.64, 0.05, 0.44), (0.0, 0.30, 0.0)),
    box("Leg_FL", "steel", (0.06, 0.80, 0.06), (-0.30, 0.42, 0.20)),
    box("Leg_FR", "steel", (0.06, 0.80, 0.06), (0.30, 0.42, 0.20)),
    box("Leg_RL", "steel", (0.06, 0.80, 0.06), (-0.30, 0.42, -0.20)),
    box("Leg_RR", "steel", (0.06, 0.80, 0.06), (0.30, 0.42, -0.20)),
    box("Tablet", "panel", (0.40, 0.28, 0.04), (0.0, 1.06, -0.06)),
    box("Tablet_Screen", "screen", (0.35, 0.22, 0.01), (0.0, 1.06, -0.03)),
    box("Diagnostic_Connector", "rubber", (0.14, 0.09, 0.20), (0.34, 0.94, 0.16)),
], note="Scan tool on a wheeled cart with the OBD connector on the top tray."))

_add(_equipment("battery_tester", "Battery tester trolley", "electrical", [
    box("Base", "panel", (0.62, 0.10, 0.44), (0.0, 0.12, 0.0)),
    box("Castor_FL", "rubber", (0.10, 0.08, 0.10), (-0.24, 0.04, 0.16)),
    box("Castor_FR", "rubber", (0.10, 0.08, 0.10), (0.24, 0.04, 0.16)),
    box("Castor_RL", "rubber", (0.10, 0.08, 0.10), (-0.24, 0.04, -0.16)),
    box("Castor_RR", "rubber", (0.10, 0.08, 0.10), (0.24, 0.04, -0.16)),
    box("Tester_Body", "accent", (0.48, 0.34, 0.34), (0.0, 0.36, 0.0)),
    box("Tester_Display", "screen", (0.26, 0.12, 0.02), (0.0, 0.46, 0.17)),
    box("Clamp_Positive", "rubber", (0.09, 0.16, 0.06), (0.30, 0.62, 0.06)),
    box("Clamp_Negative", "rubber", (0.09, 0.16, 0.06), (-0.30, 0.62, 0.06)),
    box("Cable", "rubber", (0.04, 0.34, 0.04), (0.28, 0.62, -0.06)),
], note="Bench battery tester with heavy-duty clamps on a trolley."))

_add(_equipment("battery_charger", "Battery charger cabinet", "electrical", [
    box("Body", "panel", (0.60, 1.10, 0.46), (0.0, 0.75, 0.0)),
    box("Front_Panel", "accent", (0.52, 0.44, 0.03), (0.0, 1.04, 0.24)),
    box("Gauge", "screen", (0.20, 0.14, 0.02), (-0.12, 1.10, 0.25)),
    box("Switch", "steel", (0.10, 0.10, 0.04), (0.16, 1.10, 0.25)),
    box("Plinth", "steel", (0.56, 0.20, 0.42), (0.0, 0.10, 0.0)),
    box("Cable_Coil", "rubber", (0.24, 0.12, 0.14), (0.0, 0.32, 0.30)),
    box("Clamp", "steel", (0.08, 0.14, 0.06), (0.28, 0.32, 0.30)),
], note="Wheeled charger cabinet: gauge, switch and the coiled charge leads."))

_add(_equipment("oscilloscope", "Oscilloscope on a mobile stand", "electrical", [
    box("Stand_Base", "panel", (0.70, 0.10, 0.50), (0.0, 0.09, 0.0)),
    box("Stand_Castor_L", "rubber", (0.10, 0.08, 0.10), (-0.28, 0.04, 0.0)),
    box("Stand_Castor_R", "rubber", (0.10, 0.08, 0.10), (0.28, 0.04, 0.0)),
    box("Column", "steel", (0.10, 1.00, 0.10), (0.0, 0.60, 0.0)),
    box("Scope_Body", "panel", (0.46, 0.34, 0.30), (0.0, 1.24, 0.0)),
    box("Scope_Screen", "screen", (0.34, 0.24, 0.02), (0.0, 1.26, 0.16)),
    box("Probe_A", "rubber", (0.05, 0.06, 0.20), (-0.20, 0.96, 0.14)),
    box("Probe_B", "rubber", (0.05, 0.06, 0.20), (0.20, 0.96, 0.14)),
], note="Two-channel oscilloscope on a mobile stand with the probe leads racked below it."))

_add(_equipment("electrical_cabinet", "Electrical distribution cabinet", "electrical", [
    box("Body", "panel", (1.00, 1.70, 0.36), (0.0, 1.00, 0.0)),
    box("Door", "steel", (0.92, 1.58, 0.05), (0.0, 1.00, 0.19)),
    box("Handle", "accent", (0.04, 0.24, 0.04), (0.38, 1.00, 0.23)),
    box("Breaker_Row_1", "steel", (0.70, 0.10, 0.03), (0.0, 1.44, 0.22)),
    box("Breaker_Row_2", "steel", (0.70, 0.10, 0.03), (0.0, 1.26, 0.22)),
    box("Label_Board", "screen", (0.40, 0.14, 0.02), (0.0, 1.06, 0.22)),
    box("Plinth", "rubber", (0.96, 0.16, 0.32), (0.0, 0.08, 0.0)),
], note="Breaker cabinet with two DIN rows and a label board."))

_add(_equipment("wiring_station", "Wiring and harness station", "electrical", [
    box("Bench_Top", "panel", (1.60, 0.08, 0.70), (0.0, 0.90, 0.0)),
    box("Leg_FL", "steel", (0.08, 0.86, 0.08), (-0.72, 0.43, 0.28)),
    box("Leg_FR", "steel", (0.08, 0.86, 0.08), (0.72, 0.43, 0.28)),
    box("Leg_RL", "steel", (0.08, 0.86, 0.08), (-0.72, 0.43, -0.28)),
    box("Leg_RR", "steel", (0.08, 0.86, 0.08), (0.72, 0.43, -0.28)),
    box("Harness_Board", "accent", (1.20, 0.80, 0.06), (0.0, 1.38, -0.26)),
    cyl("Wire_Reel", "steel", 0.20, 0.18, (0.58, 1.12, 0.06), axis="x"),
    box("Crimp_Tool", "rubber", (0.22, 0.06, 0.08), (-0.40, 0.97, 0.14)),
], note="A wiring bench with a harness board on the back and a cable reel on the top."))

_add(_equipment("electrical_bench", "Electrical test bench", "electrical", [
    box("Bench_Top", "panel", (1.80, 0.08, 0.80), (0.0, 0.92, 0.0)),
    box("Drawer_Unit", "steel", (0.60, 0.74, 0.70), (0.56, 0.55, 0.0)),
    box("Leg_L", "steel", (0.10, 0.88, 0.70), (-0.82, 0.44, 0.0)),
    box("Mat", "rubber", (0.80, 0.02, 0.50), (-0.36, 0.97, 0.0)),
    box("PSU", "panel", (0.36, 0.24, 0.30), (-0.66, 1.08, -0.20)),
    box("PSU_Display", "screen", (0.22, 0.10, 0.02), (-0.66, 1.12, -0.04)),
    box("Meter", "accent", (0.18, 0.26, 0.12), (-0.18, 1.09, -0.24)),
], note="Static-dissipative bench with a power supply and a bench meter on the riser."))

# --- mechanical repair ------------------------------------------------------
_add(_equipment("two_post_lift", "Two-post vehicle lift", "mechanical", [
    box("Post_Left", "accent", (0.36, 3.60, 0.42), (-1.45, 1.80, 0.0)),
    box("Post_Right", "accent", (0.36, 3.60, 0.42), (1.45, 1.80, 0.0)),
    box("Post_Left_Base", "steel", (0.60, 0.08, 0.66), (-1.45, 0.04, 0.0)),
    box("Post_Right_Base", "steel", (0.60, 0.08, 0.66), (1.45, 0.04, 0.0)),
    box("Carriage_Left", "steel", (0.30, 0.70, 0.26), (-1.45, 1.30, 0.30)),
    box("Carriage_Right", "steel", (0.30, 0.70, 0.26), (1.45, 1.30, 0.30)),
    box("Arm_FL", "steel", (0.18, 0.14, 1.10), (-1.05, 1.02, 0.30)),
    box("Arm_FR", "steel", (0.18, 0.14, 1.10), (1.05, 1.02, 0.30)),
    box("Arm_RL", "steel", (0.18, 0.14, 1.10), (-1.05, 1.02, -0.30)),
    box("Arm_RR", "steel", (0.18, 0.14, 1.10), (1.05, 1.02, -0.30)),
    box("Crossbar", "trim", (2.90, 0.24, 0.24), (0.0, 3.64, 0.0)),
], bay_allowed=True,
    note="Two-post lift with four swing arms; the posts stand either side of the vehicle bay.",
    vehicle_support_height_m=1.09))

_add(_equipment("engine_hoist", "Engine hoist (crane)", "mechanical", [
    box("Leg_Left", "steel", (0.10, 0.10, 1.60), (-0.50, 0.14, 0.0)),
    box("Leg_Right", "steel", (0.10, 0.10, 1.60), (0.50, 0.14, 0.0)),
    box("Cross_Member", "steel", (1.10, 0.12, 0.12), (0.0, 0.14, -0.72)),
    box("Upright", "accent", (0.16, 1.90, 0.16), (0.0, 1.09, -0.60)),
    box("Jib", "accent", (0.14, 0.14, 1.60), (0.0, 1.90, 0.10)),
    box("Jib_Brace", "steel", (0.10, 0.10, 0.90), (0.0, 1.62, -0.10)),
    box("Ram", "steel", (0.12, 1.10, 0.12), (0.0, 1.26, -0.34)),
    box("Chain", "rubber", (0.04, 0.80, 0.04), (0.0, 1.48, 0.86)),
    box("Hook", "steel", (0.16, 0.12, 0.08), (0.0, 1.02, 0.86)),
    box("Castor_FL", "rubber", (0.16, 0.16, 0.16), (-0.50, 0.08, 0.66)),
    box("Castor_FR", "rubber", (0.16, 0.16, 0.16), (0.50, 0.08, 0.66)),
    box("Castor_R", "rubber", (0.18, 0.16, 0.18), (0.0, 0.08, -0.74)),
], bay_allowed=True, note="Folding engine crane with a hydraulic ram and a hook on a chain."))

_add(_equipment("transmission_jack", "Transmission jack", "mechanical", [
    box("Base", "panel", (0.60, 0.10, 0.90), (0.0, 0.14, 0.0)),
    box("Castor_FL", "rubber", (0.12, 0.10, 0.12), (-0.24, 0.05, 0.36)),
    box("Castor_FR", "rubber", (0.12, 0.10, 0.12), (0.24, 0.05, 0.36)),
    box("Castor_RL", "rubber", (0.12, 0.10, 0.12), (-0.24, 0.05, -0.36)),
    box("Castor_RR", "rubber", (0.12, 0.10, 0.12), (0.24, 0.05, -0.36)),
    box("Lift_Column", "steel", (0.26, 0.44, 0.26), (0.0, 0.40, 0.0)),
    box("Saddle", "accent", (0.52, 0.10, 0.56), (0.0, 0.66, 0.0)),
    box("Handle", "steel", (0.06, 1.00, 0.06), (0.0, 0.90, 0.42)),
], bay_allowed=True, note="Low transmission jack with a tilting saddle and a long handle."))

_add(_equipment("engine_stand", "Engine stand (workstation)", "mechanical", [
    box("Base_Left", "steel", (0.10, 0.10, 1.00), (-0.44, 0.10, 0.0)),
    box("Base_Right", "steel", (0.10, 0.10, 1.00), (0.44, 0.10, 0.0)),
    box("Base_Cross", "steel", (1.00, 0.10, 0.10), (0.0, 0.10, -0.44)),
    box("Castor_FL", "rubber", (0.14, 0.12, 0.14), (-0.44, 0.06, 0.44)),
    box("Castor_FR", "rubber", (0.14, 0.12, 0.14), (0.44, 0.06, 0.44)),
    box("Castor_RL", "rubber", (0.14, 0.12, 0.14), (-0.44, 0.06, -0.44)),
    box("Castor_RR", "rubber", (0.14, 0.12, 0.14), (0.44, 0.06, -0.44)),
    box("Upright", "accent", (0.16, 1.10, 0.16), (0.0, 0.65, -0.34)),
    box("Mounting_Plate", "steel", (0.50, 0.50, 0.06), (0.0, 1.02, -0.10)),
    cyl("Rotating_Hub", "steel", 0.10, 0.24, (0.0, 1.02, -0.22), axis="z"),
], bay_allowed=True, note="Engine stand: the block bolts to the plate and the hub lets it turn."))

_add(_equipment("tool_cabinet", "Mechanic tool cabinet", "mechanical", [
    box("Body", "accent", (1.20, 1.00, 0.52), (0.0, 0.62, 0.0)),
    box("Drawer_1", "steel", (1.10, 0.16, 0.04), (0.0, 0.30, 0.27)),
    box("Drawer_2", "steel", (1.10, 0.16, 0.04), (0.0, 0.52, 0.27)),
    box("Drawer_3", "steel", (1.10, 0.16, 0.04), (0.0, 0.74, 0.27)),
    box("Drawer_4", "steel", (1.10, 0.18, 0.04), (0.0, 0.97, 0.27)),
    box("Top_Mat", "rubber", (1.16, 0.04, 0.48), (0.0, 1.14, 0.0)),
    box("Castor_FL", "rubber", (0.12, 0.12, 0.12), (-0.46, 0.06, 0.18)),
    box("Castor_FR", "rubber", (0.12, 0.12, 0.12), (0.46, 0.06, 0.18)),
    box("Castor_RL", "rubber", (0.12, 0.12, 0.12), (-0.46, 0.06, -0.18)),
    box("Castor_RR", "rubber", (0.12, 0.12, 0.12), (0.46, 0.06, -0.18)),
], note="Roll cabinet with four drawers and a rubber top mat."))

_add(_equipment("parts_rack", "Parts rack (shelving)", "mechanical", [
    box("Upright_FL", "steel", (0.08, 2.10, 0.08), (-0.90, 1.05, 0.30)),
    box("Upright_FR", "steel", (0.08, 2.10, 0.08), (0.90, 1.05, 0.30)),
    box("Upright_RL", "steel", (0.08, 2.10, 0.08), (-0.90, 1.05, -0.30)),
    box("Upright_RR", "steel", (0.08, 2.10, 0.08), (0.90, 1.05, -0.30)),
    box("Shelf_1", "panel", (1.80, 0.05, 0.66), (0.0, 0.55, 0.0)),
    box("Shelf_2", "panel", (1.80, 0.05, 0.66), (0.0, 1.10, 0.0)),
    box("Shelf_3", "panel", (1.80, 0.05, 0.66), (0.0, 1.65, 0.0)),
    box("Bin_1", "accent", (0.44, 0.26, 0.40), (-0.55, 1.26, 0.0)),
    box("Bin_2", "accent", (0.44, 0.26, 0.40), (0.10, 1.26, 0.0)),
    box("Bin_3", "accent", (0.44, 0.26, 0.40), (0.55, 0.71, 0.0)),
], note="Three-tier parts shelving with storage bins."))

# --- tuning studio ----------------------------------------------------------
_add(_equipment("ecu_tuning_station", "ECU tuning workstation", "tuning", [
    box("Desk_Top", "panel", (1.90, 0.07, 0.80), (0.0, 0.92, 0.0)),
    box("Desk_Leg_L", "steel", (0.08, 0.88, 0.72), (-0.86, 0.44, 0.0)),
    box("Desk_Leg_R", "steel", (0.08, 0.88, 0.72), (0.86, 0.44, 0.0)),
    box("Monitor", "panel", (0.86, 0.50, 0.05), (0.0, 1.28, -0.26)),
    box("Monitor_Screen", "screen", (0.80, 0.44, 0.01), (0.0, 1.28, -0.22)),
    box("Monitor_Stand", "steel", (0.10, 0.20, 0.10), (0.0, 1.00, -0.26)),
    box("Tower", "panel", (0.22, 0.46, 0.44), (0.68, 0.28, 0.0)),
    box("Keyboard", "rubber", (0.44, 0.03, 0.16), (-0.10, 0.97, 0.18)),
    box("ECU_Box", "accent", (0.28, 0.10, 0.22), (-0.60, 1.00, 0.06)),
], note="Tuning desk with a monitor, a tower and an ECU on the desk for bench flashing."))

_add(_equipment("rolling_road", "Rolling road (dyno) rollers", "tuning", [
    box("Frame", "panel", (2.60, 0.12, 3.20), (0.0, 0.10, 0.0)),
    box("Roller_Front", "steel", (2.20, 0.22, 0.34), (0.0, 0.22, 0.74)),
    box("Roller_Rear", "steel", (2.20, 0.22, 0.34), (0.0, 0.22, -0.74)),
    box("Roller_Left", "steel", (0.34, 0.22, 2.20), (-1.10, 0.22, 0.0)),
    box("Roller_Right", "steel", (0.34, 0.22, 2.20), (1.10, 0.22, 0.0)),
    box("Tie_Down_Left", "accent", (0.10, 0.16, 0.30), (-1.28, 0.28, 1.20)),
    box("Tie_Down_Right", "accent", (0.10, 0.16, 0.30), (1.28, 0.28, 1.20)),
    box("Sensor_Arm", "steel", (0.10, 0.90, 0.10), (1.44, 0.60, 1.30)),
], bay_allowed=True,
    note="Rolling road under the vehicle bay: four rollers and a tie-down point either side.",
    vehicle_support_height_m=0.33))

_add(_equipment("dyno_console", "Performance diagnostic console", "tuning", [
    box("Console_Body", "panel", (1.10, 1.00, 0.50), (0.0, 0.62, 0.0)),
    box("Console_Slope", "accent", (1.10, 0.30, 0.30), (0.0, 1.26, -0.10)),
    box("Screen_Upper", "screen", (0.72, 0.30, 0.02), (0.0, 1.34, 0.06)),
    box("Screen_Lower", "screen", (0.72, 0.20, 0.02), (0.0, 0.94, 0.26)),
    box("Plinth", "rubber", (1.06, 0.12, 0.46), (0.0, 0.06, 0.0)),
    box("Printer", "steel", (0.36, 0.14, 0.30), (-0.30, 1.06, 0.22)),
], note="Dyno control console with two read-out screens and a data printer."))

_add(_equipment("wheel_display_rack", "Wheel and tyre display rack", "tuning", [
    box("Upright_L", "steel", (0.10, 2.00, 0.36), (-1.00, 1.00, 0.0)),
    box("Upright_R", "steel", (0.10, 2.00, 0.36), (1.00, 1.00, 0.0)),
    box("Rail_Top", "steel", (2.10, 0.10, 0.36), (0.0, 1.98, 0.0)),
    box("Rail_1", "panel", (2.00, 0.06, 0.40), (0.0, 0.72, 0.0)),
    box("Rail_2", "panel", (2.00, 0.06, 0.40), (0.0, 1.38, 0.0)),
    cyl("Wheel_1", "accent", 0.30, 0.24, (-0.62, 0.95, 0.0), axis="z"),
    cyl("Wheel_2", "panel", 0.30, 0.24, (0.0, 0.95, 0.0), axis="z"),
    cyl("Wheel_3", "accent", 0.30, 0.24, (0.62, 0.95, 0.0), axis="z"),
    cyl("Wheel_4", "panel", 0.30, 0.24, (-0.62, 1.62, 0.0), axis="z"),
    cyl("Wheel_5", "accent", 0.30, 0.24, (0.62, 1.62, 0.0), axis="z"),
], note="Two-tier rack displaying five wheel and tyre sets; the wheels are display copies, "
        "not replacements for a vehicle's own wheels."))

_add(_equipment("body_kit_display", "Body kit display rack", "tuning", [
    box("Upright_L", "steel", (0.10, 1.90, 0.34), (-1.10, 0.95, 0.0)),
    box("Upright_R", "steel", (0.10, 1.90, 0.34), (1.10, 0.95, 0.0)),
    box("Panel_Lower", "accent", (2.00, 0.70, 0.10), (0.0, 0.55, 0.10)),
    box("Panel_Upper", "panel", (2.00, 0.70, 0.10), (0.0, 1.42, 0.10)),
    box("Skirt_Left", "panel", (0.50, 0.16, 0.60), (-0.62, 0.12, 0.34)),
    box("Skirt_Right", "panel", (0.50, 0.16, 0.60), (0.62, 0.12, 0.34)),
], note="Wall rack holding two body-kit panels and a pair of side skirts."))

_add(_equipment("spoiler_display", "Spoiler display rack", "tuning", [
    box("Upright_L", "steel", (0.08, 1.70, 0.30), (-0.90, 0.85, 0.0)),
    box("Upright_R", "steel", (0.08, 1.70, 0.30), (0.90, 0.85, 0.0)),
    box("Arm_1", "steel", (0.08, 0.08, 0.60), (-0.90, 1.30, 0.20)),
    box("Arm_2", "steel", (0.08, 0.08, 0.60), (0.90, 1.30, 0.20)),
    box("Spoiler_1", "accent", (1.60, 0.06, 0.30), (0.0, 1.34, 0.34)),
    box("Spoiler_2", "panel", (1.50, 0.06, 0.28), (0.0, 0.86, 0.34)),
], note="Wall rack carrying two rear spoilers on a pair of arms."))

_add(_equipment("exhaust_display", "Performance exhaust display", "tuning", [
    box("Board", "panel", (1.90, 1.50, 0.08), (0.0, 1.10, -0.10)),
    cyl("Silencer_1", "accent", 0.14, 0.60, (-0.55, 1.50, 0.08), axis="x"),
    cyl("Pipe_1", "steel", 0.06, 0.70, (-0.55, 1.50, 0.08), axis="x"),
    cyl("Silencer_2", "panel", 0.12, 0.50, (0.40, 1.05, 0.08), axis="x"),
    cyl("Tip_2", "steel", 0.08, 0.28, (0.92, 1.05, 0.08), axis="x"),
    cyl("Tip_1", "steel", 0.09, 0.26, (-1.10, 1.50, 0.08), axis="x"),
    box("Hook_Row", "steel", (1.70, 0.05, 0.06), (0.0, 0.45, 0.02)),
], note="Wall board carrying two exhaust systems: silencer, pipe and tip."))

_add(_equipment("customization_bench", "Customization workbench", "tuning", [
    box("Bench_Top", "panel", (1.80, 0.08, 0.80), (0.0, 0.92, 0.0)),
    box("Leg_L", "steel", (0.10, 0.88, 0.70), (-0.82, 0.44, 0.0)),
    box("Leg_R", "steel", (0.10, 0.88, 0.70), (0.82, 0.44, 0.0)),
    box("Sample_Board", "accent", (1.40, 0.60, 0.05), (0.0, 1.34, -0.30)),
    box("Trim_Sheet", "steel", (0.60, 0.30, 0.03), (-0.36, 1.34, -0.26)),
    box("Trim_Sheet_B", "panel", (0.60, 0.30, 0.03), (0.36, 1.34, -0.26)),
    cyl("Paint_Can_1", "accent", 0.08, 0.20, (-0.60, 1.06, 0.16)),
    cyl("Paint_Can_2", "steel", 0.08, 0.20, (-0.36, 1.06, 0.16)),
], note="Workbench with a paint sample board and a pair of colour cans."))

_add(_equipment("light_tunnel_rig", "Professional automotive lighting rig", "tuning", [
    box("Stand_L", "steel", (0.10, 2.20, 0.40), (-1.40, 1.10, 0.0)),
    box("Stand_R", "steel", (0.10, 2.20, 0.40), (1.40, 1.10, 0.0)),
    box("Bar_Top", "panel", (2.90, 0.14, 0.30), (0.0, 2.22, 0.0)),
    box("Light_Top", "led", (2.70, 0.06, 0.24), (0.0, 2.13, 0.0)),
    box("Light_Mid", "led", (2.70, 0.06, 0.24), (0.0, 1.55, 0.0)),
    box("Light_Low", "led", (2.70, 0.06, 0.24), (0.0, 0.97, 0.0)),
    box("Baffle_Back", "panel", (2.80, 2.00, 0.04), (0.0, 1.55, -0.20)),
], note="A three-bar inspection rig: the light bars face the aisle and the baffle behind them "
        "stops the beam."))

_add(_equipment("tyre_changer", "Tyre changer", "tuning", [
    box("Body", "accent", (0.70, 0.90, 0.70), (0.0, 0.45, 0.0)),
    box("Post", "steel", (0.16, 1.05, 0.16), (0.0, 1.42, -0.30)),
    box("Motor_Arm", "steel", (0.12, 0.12, 0.70), (0.0, 1.06, 0.02)),
    cyl("Turntable", "steel", 0.30, 0.08, (0.0, 0.94, 0.06)),
    box("Clamp_Head", "panel", (0.34, 0.10, 0.24), (-0.44, 0.96, 0.06)),
    box("Pedal", "rubber", (0.24, 0.06, 0.16), (0.34, 0.12, 0.44)),
    box("Bead_Breaker", "panel", (0.60, 0.16, 0.30), (0.0, 0.20, 0.52)),
], note="Semi-automatic tyre changer with a turntable and a bead breaker."))

_add(_equipment("wheel_balancer", "Wheel balancer", "tuning", [
    box("Body", "accent", (0.80, 0.90, 0.60), (0.0, 0.45, 0.0)),
    box("Hood", "panel", (0.80, 0.22, 0.50), (0.0, 1.00, -0.06)),
    box("Spindle", "steel", (0.10, 0.10, 0.60), (0.0, 0.92, 0.16)),
    cyl("Wheel", "rubber", 0.30, 0.22, (0.0, 0.92, 0.34), axis="z"),
    box("Display", "screen", (0.30, 0.16, 0.02), (0.0, 1.20, 0.18)),
    box("Weight_Tray", "steel", (0.40, 0.06, 0.16), (0.54, 0.95, 0.10)),
], note="Wheel balancer with a spindle and a display; the wheel on the spindle is a display copy."))

# --- lighting ---------------------------------------------------------------
_add(_equipment("led_ceiling_light", "LED ceiling light batten", "lighting", [
    box("Housing", "panel", (1.80, 0.10, 0.26), (0.0, 0.0, 0.0)),
    box("Lens", "led", (1.70, 0.02, 0.20), (0.0, -0.06, 0.0)),
    box("Hanger_L", "steel", (0.04, 0.16, 0.04), (-0.70, 0.13, 0.0)),
    box("Hanger_R", "steel", (0.04, 0.16, 0.04), (0.70, 0.13, 0.0)),
], note="Hangs from the ceiling underside; the model origin is the housing centre."))

_add(_equipment("inspection_lamp", "Portable inspection lamp", "lighting", [
    box("Base", "panel", (0.40, 0.06, 0.40), (0.0, 0.03, 0.0)),
    box("Post", "steel", (0.06, 1.30, 0.06), (0.0, 0.68, 0.0)),
    box("Head", "accent", (0.34, 0.22, 0.12), (0.0, 1.38, 0.04)),
    box("Lens", "led", (0.28, 0.16, 0.02), (0.0, 1.38, 0.11)),
    box("Handle", "rubber", (0.06, 0.16, 0.06), (0.0, 1.22, -0.10)),
], note="Standing work lamp with an adjustable head."))

# --- furniture --------------------------------------------------------------
_add(_equipment("workbench", "Workbench", "furniture", [
    box("Top", "panel", (1.80, 0.08, 0.80), (0.0, 0.92, 0.0)),
    box("Leg_L", "steel", (0.10, 0.88, 0.72), (-0.82, 0.44, 0.0)),
    box("Leg_R", "steel", (0.10, 0.88, 0.72), (0.82, 0.44, 0.0)),
    box("Undershelf", "steel", (1.60, 0.05, 0.70), (0.0, 0.28, 0.0)),
    box("Drawer", "accent", (0.56, 0.22, 0.66), (0.50, 0.74, 0.0)),
    box("Vice", "steel", (0.20, 0.20, 0.30), (-0.66, 1.06, 0.16)),
], note="Workbench with a vice, one drawer and an undershelf."))

_add(_equipment("stool", "Workshop stool", "furniture", [
    cyl("Seat", "accent", 0.20, 0.08, (0.0, 0.56, 0.0)),
    cyl("Column", "steel", 0.05, 0.46, (0.0, 0.30, 0.0)),
    cyl("Base", "panel", 0.24, 0.06, (0.0, 0.05, 0.0)),
    box("Castor_FL", "rubber", (0.08, 0.08, 0.08), (-0.16, 0.04, 0.16)),
    box("Castor_FR", "rubber", (0.08, 0.08, 0.08), (0.16, 0.04, 0.16)),
    box("Castor_RL", "rubber", (0.08, 0.08, 0.08), (-0.16, 0.04, -0.16)),
    box("Castor_RR", "rubber", (0.08, 0.08, 0.08), (0.16, 0.04, -0.16)),
], note="Round workshop stool on castors."))

_add(_equipment("office_chair", "Office chair", "furniture", [
    box("Seat", "panel", (0.48, 0.08, 0.46), (0.0, 0.48, 0.0)),
    box("Back", "accent", (0.44, 0.46, 0.08), (0.0, 0.80, -0.20)),
    cyl("Column", "steel", 0.04, 0.40, (0.0, 0.26, 0.0)),
    box("Base_Cross_A", "steel", (0.58, 0.05, 0.06), (0.0, 0.05, 0.0)),
    box("Base_Cross_B", "steel", (0.06, 0.05, 0.58), (0.0, 0.05, 0.0)),
    box("Arm_L", "panel", (0.06, 0.24, 0.30), (-0.28, 0.62, 0.0)),
    box("Arm_R", "panel", (0.06, 0.24, 0.30), (0.28, 0.62, 0.0)),
], note="Swivel office chair."))

_add(_equipment("tyre_stack", "Tyre stack", "furniture", [
    box("Pallet", "panel", (0.70, 0.06, 0.70), (0.0, 0.03, 0.0)),
    cyl("Tyre_1", "rubber", 0.30, 0.20, (0.0, 0.16, 0.0)),
    cyl("Tyre_2", "rubber", 0.30, 0.20, (0.0, 0.37, 0.0)),
    cyl("Tyre_3", "rubber", 0.30, 0.20, (0.0, 0.58, 0.0)),
    cyl("Tyre_4", "rubber", 0.30, 0.20, (0.0, 0.79, 0.0)),
], note="Four stacked tyres on a pallet."))

_add(_equipment("wall_clock", "Wall clock", "furniture", [
    cyl("Case", "panel", 0.24, 0.06, (0.0, 0.0, 0.0), axis="z"),
    cyl("Face", "steel", 0.21, 0.07, (0.0, 0.0, 0.0), axis="z"),
    box("Hand_Hour", "rubber", (0.02, 0.12, 0.02), (0.0, 0.06, 0.04)),
    box("Hand_Minute", "rubber", (0.02, 0.17, 0.02), (0.06, 0.0, 0.04)),
], note="Wall clock; the model origin is the centre of the face."))

_add(_equipment("fire_extinguisher", "Fire extinguisher", "furniture", [
    box("Wall_Bracket", "panel", (0.06, 0.24, 0.16), (-0.10, 0.42, 0.0)),
    cyl("Bottle", "accent", 0.09, 0.50, (0.0, 0.29, 0.0)),
    cyl("Valve", "steel", 0.04, 0.10, (0.0, 0.60, 0.0)),
    box("Handle", "steel", (0.10, 0.03, 0.04), (0.07, 0.66, 0.0)),
    box("Hose", "rubber", (0.04, 0.30, 0.04), (0.10, 0.40, 0.0)),
], note="Wall-mounted extinguisher on a bracket."))

_add(_equipment("air_hose_reel", "Air hose reel", "furniture", [
    box("Bracket", "panel", (0.20, 0.50, 0.10), (0.0, 0.0, -0.06)),
    cyl("Drum", "accent", 0.24, 0.20, (0.0, 0.0, 0.14), axis="z"),
    cyl("Flange_Front", "steel", 0.26, 0.03, (0.0, 0.0, 0.05), axis="z"),
    cyl("Flange_Rear", "steel", 0.26, 0.03, (0.0, 0.0, 0.23), axis="z"),
    box("Hose", "rubber", (0.05, 0.90, 0.05), (0.10, -0.48, 0.14)),
    box("Gun", "steel", (0.08, 0.18, 0.10), (0.10, -0.98, 0.14)),
], note="Wall-mounted air hose reel; the model origin is the bracket centre."))

# -------------------------------------------------------------- design helpers
def place(wall: str, slot: int, equipment_id: str) -> dict[str, Any]:
    """A wall placement: the item's back is flush with the wall, its front faces the room.

    The position is computed from the item's own part bounds, so the back face
    touches the wall plane exactly and the item is centred on the slot.
    """
    entry = EQUIPMENT[equipment_id]
    slots = ROOM["wall_slots"][wall]
    low, high = parts_bounds(entry["parts"])
    centre_x = (low[0] + high[0]) / 2.0
    if wall == "back":
        return {"equipment_id": equipment_id, "wall": wall, "slot": slot,
                "position_m": [slots["slots_x_m"][slot] + centre_x, 0.0,
                               slots["wall_plane_z_m"] + low[2]],
                "rotation_y_deg": slots["rotation_deg"]}
    if wall == "front":
        return {"equipment_id": equipment_id, "wall": wall, "slot": slot,
                "position_m": [slots["slots_x_m"][slot] - centre_x, 0.0,
                               slots["wall_plane_z_m"] - low[2]],
                "rotation_y_deg": slots["rotation_deg"]}
    if wall == "left":
        return {"equipment_id": equipment_id, "wall": wall, "slot": slot,
                "position_m": [slots["wall_plane_x_m"] - low[2], 0.0,
                               slots["slots_z_m"][slot] + centre_x],
                "rotation_y_deg": slots["rotation_deg"]}
    if wall == "right":
        return {"equipment_id": equipment_id, "wall": wall, "slot": slot,
                "position_m": [slots["wall_plane_x_m"] + low[2], 0.0,
                               slots["slots_z_m"][slot] - centre_x],
                "rotation_y_deg": slots["rotation_deg"]}
    raise ValueError(f"unknown wall {wall!r}")


def bay(equipment_id: str, x: float = 0.0, z: float = 0.0,
        rotation_y_deg: float = 0.0) -> dict[str, Any]:
    """A placement in the vehicle bay (a lift, a jack, a drain unit or the dyno rollers)."""
    return {"equipment_id": equipment_id, "wall": "vehicle_bay", "slot": None,
            "position_m": [float(x), 0.0, float(z)], "rotation_y_deg": float(rotation_y_deg)}


def ceiling_light(index: int) -> dict[str, Any]:
    """A ceiling light hung at one of the standard ceiling positions.

    The hanger tops touch the ceiling slab underside, so the light hangs from the
    ceiling and never floats.
    """
    position = ROOM["ceiling_light_positions_m"][index % len(ROOM["ceiling_light_positions_m"])]
    low, high = parts_bounds(EQUIPMENT["led_ceiling_light"]["parts"])
    return {"equipment_id": "led_ceiling_light", "wall": "ceiling", "slot": index,
            "position_m": [position[0], ROOM_HEIGHT_M - high[1], position[2]],
            "rotation_y_deg": 0.0}


# ----------------------------------------------------------------- 16 designs
CATEGORY_META: dict[str, dict[str, str]] = {
    "oil_change": {"name": "Oil change garage", "folder": "oil_change",
                   "purpose": "Draining, refilling and filter service on a low-rise lift or a drain unit."},
    "electrical": {"name": "Automotive electrical garage", "folder": "electrical",
                   "purpose": "Fault finding, battery service, harness repair and bench diagnostics."},
    "mechanical": {"name": "Mechanical repair garage", "folder": "mechanical",
                   "purpose": "Two-post lift repairs, engine and transmission work, hand tool bays."},
    "tuning": {"name": "Tuning studio", "folder": "tuning",
                "purpose": "ECU tuning, rolling-road measurement and parts display for exterior tuning."},
}

# Each design is authored here once: palette, lighting, furniture and equipment.
# The room geometry is never written here, because it is shared (ROOM).
DESIGNS: list[dict[str, Any]] = []


def _design(config_id: str, category: str, design_index: int, name: str,
            finish: dict[str, Any], furniture: list[dict[str, Any]],
            equipment: list[dict[str, Any]], lighting: dict[str, Any],
            notes: str) -> None:
    DESIGNS.append({
        "config_id": config_id,
        "asset_id": config_id.upper().replace("_", "-"),
        "category": category,
        "category_name": CATEGORY_META[category]["name"],
        "design_index": design_index,
        "name": name,
        "room_id": ROOM["room_id"],
        "room_geometry": "shared_base_room",
        "finish": finish,
        "lighting": lighting,
        "furniture": furniture,
        "equipment": equipment,
        "notes": notes,
    })


def _finish(floor: str, floor_roughness: float, floor_metalness: float,
            wall_lower: str, wall_upper: str, ceiling: str, trim: str, door: str,
            steel: str, accent: str, panel: str, rubber: str, led: str,
            floor_material: str) -> dict[str, Any]:
    return {
        "floor": {"material": floor_material, "colour": floor,
                  "roughness": floor_roughness, "metalness": floor_metalness},
        "room": {"wall_lower": wall_lower, "wall_upper": wall_upper, "ceiling": ceiling,
                 "trim": trim, "door": door},
        "equipment": {"steel": steel, "accent": accent, "panel": panel,
                      "rubber": rubber, "led": led},
    }


def _lighting(key_kelvin: int, fill_kelvin: int, key_intensity: float, fill_intensity: float,
              ambient_intensity: float, led_colour: str, batten_count: int) -> dict[str, Any]:
    """Lighting levels for one design.

    The authored numbers are relative levels (a bright bay is 1.2, a dark studio
    0.85). Three.js lights use physical units, so each level carries a gain:
    without it a workshop interior renders almost black. The ratio between the
    designs is unchanged.
    """
    return {
        "key": {"kelvin": key_kelvin, "intensity": round(key_intensity * 1.8, 3)},
        "fill": {"kelvin": fill_kelvin, "intensity": round(fill_intensity * 1.5, 3)},
        "ambient": {"intensity": round(ambient_intensity * 2.4, 3)},
        "ceiling_battens": [ceiling_light(i) for i in range(batten_count)],
        "led_colour": led_colour,
    }


# --- oil change --------------------------------------------------------------
_design("oil_change_design_01", "oil_change", 1, "Oil Change Bay 1 — Pit Lane Industrial",
        _finish("#3b4148", 0.35, 0.05, "#1e2831", "#c9d2da", "#1b1f24", "#79858f", "#2b3138",
                "#8b97a2", "#c2410c", "#2a2f35", "#1a1a1a", "#cfe6ff", "epoxy"),
        [place("back", 0, "storage_cabinet"), place("left", 5, "stool"), place("left", 4, "workbench")],
        [bay("low_rise_scissor_lift"), bay("oil_drain_unit", 2.6, 0.0),
         place("back", 4, "oil_dispensing_station"), place("back", 2, "oil_storage_tank"),
         place("left", 2, "oil_filter_rack"), place("right", 1, "workbench"),
         place("right", 3, "tool_cabinet"), place("front", 1, "parts_rack")],
        _lighting(5000, 6200, 1.15, 0.55, 0.28, "#bfe3ff", 6),
        "Industrial pit-lane finish: dark epoxy floor, grey upper walls, orange accents.")

_design("oil_change_design_02", "oil_change", 2, "Oil Change Bay 2 — Clean White Service",
        _finish("#dfe4e8", 0.30, 0.02, "#2f6f9f", "#f2f5f7", "#e8edf1", "#9aa6b1", "#3a6f9c",
                "#9aa6b1", "#1d4ed8", "#d7dde3", "#1c1c1c", "#e7f4ff", "epoxy"),
        [place("back", 0, "workbench"), place("left", 5, "office_chair"), place("left", 4, "stool")],
        [bay("low_rise_scissor_lift"), bay("oil_drain_unit", 2.6, 0.0),
         place("back", 3, "oil_dispensing_station"), place("back", 1, "oil_storage_tank"),
         place("left", 1, "oil_filter_rack"), place("right", 0, "storage_cabinet"),
         place("right", 2, "workbench"), place("right", 4, "tool_cabinet"),
         place("front", 0, "parts_rack")],
        _lighting(5600, 5600, 1.25, 0.6, 0.35, "#e8f4ff", 6),
        "Bright white service bay with a blue band at the bottom of the walls.")

_design("oil_change_design_03", "oil_change", 3, "Oil Change Bay 3 — Graphite Workshop",
        _finish("#25282c", 0.55, 0.08, "#14171a", "#3d4247", "#16191c", "#5c636a", "#3a3f44",
                "#6d757c", "#0ea5a4", "#22262a", "#151515", "#9ff3f0", "polished_concrete"),
        [place("back", 0, "stool"), place("left", 5, "workbench"), place("left", 4, "storage_cabinet")],
        [bay("low_rise_scissor_lift"), bay("oil_drain_unit", 2.6, 0.0),
         place("back", 4, "oil_dispensing_station"), place("back", 1, "oil_storage_tank"),
         place("left", 2, "oil_filter_rack"), place("right", 0, "parts_rack"),
         place("right", 2, "tool_cabinet"), place("front", 1, "workbench")],
        _lighting(4200, 5000, 1.05, 0.5, 0.22, "#9ff3f0", 4),
        "Graphite and teal: polished concrete floor, dark walls, cool LED battens.")

_design("oil_change_design_04", "oil_change", 4, "Oil Change Bay 4 — Classic Yellow & Black",
        _finish("#4a4a44", 0.45, 0.04, "#1c1c1c", "#e8c33a", "#26262a", "#8b8b8b", "#2a2a2a",
                "#8b8b8b", "#e8c33a", "#2c2c2c", "#1a1a1a", "#fff3c4", "tile"),
        [place("back", 0, "workbench"), place("left", 5, "storage_cabinet"), place("left", 4, "stool")],
        [bay("low_rise_scissor_lift"), bay("oil_drain_unit", 2.6, 0.0),
         place("back", 4, "oil_dispensing_station"), place("back", 2, "oil_storage_tank"),
         place("left", 1, "oil_filter_rack"), place("right", 1, "parts_rack"),
         place("right", 3, "tool_cabinet"), place("front", 0, "workbench")],
        _lighting(4000, 4500, 1.1, 0.5, 0.25, "#ffe7a3", 4),
        "Classic yellow band over black walls and a tiled service floor.")

# --- automotive electrical ---------------------------------------------------
_design("electrical_design_01", "electrical", 1, "Electrical Bay 1 — Diagnostic Lab Blue",
        _finish("#2c3a48", 0.4, 0.06, "#16222d", "#7fa8c9", "#1a2430", "#6f8ba3", "#22303c",
                "#8fb3cf", "#2563eb", "#1f2b36", "#141414", "#bcdcff", "epoxy"),
        [place("back", 3, "office_chair"), place("left", 5, "stool"), place("left", 4, "parts_rack")],
        [place("back", 4, "diagnostic_scanner"), place("back", 2, "oscilloscope"),
         place("back", 0, "electrical_bench"), place("left", 3, "battery_charger"),
         place("left", 2, "battery_tester"), place("left", 1, "electrical_cabinet"),
         place("right", 0, "wiring_station"), place("right", 2, "workbench"),
         place("right", 3, "storage_cabinet"), place("front", 1, "tool_cabinet")],
        _lighting(5200, 6400, 1.1, 0.55, 0.3, "#bcdcff", 6),
        "Blue diagnostic lab: dark floor, blue upper walls, cool battens over the benches.")

_design("electrical_design_02", "electrical", 2, "Electrical Bay 2 — High-Vis Voltage Bay",
        _finish("#3a3f44", 0.45, 0.05, "#1b1f22", "#f0f4f6", "#20262b", "#8d99a3", "#2f363c",
                "#9aa7b1", "#f59e0b", "#2a3035", "#161616", "#ffe7a3", "epoxy"),
        [place("back", 3, "stool"), place("left", 5, "office_chair"), place("left", 4, "workbench")],
        [place("back", 4, "diagnostic_scanner"), place("back", 2, "battery_charger"),
         place("back", 0, "electrical_bench"), place("left", 2, "oscilloscope"),
         place("left", 1, "battery_tester"), place("left", 0, "electrical_cabinet"),
         place("right", 0, "wiring_station"), place("right", 2, "parts_rack"),
         place("right", 4, "storage_cabinet"), place("front", 0, "tool_cabinet")],
        _lighting(5600, 5600, 1.3, 0.6, 0.35, "#fff1cc", 6),
        "High-visibility bay: white upper walls, amber accents, neutral white lighting.")

_design("electrical_design_03", "electrical", 3, "Electrical Bay 3 — Dark Technical Studio",
        _finish("#1e2127", 0.6, 0.1, "#12151a", "#2c3138", "#14171c", "#4c545c", "#282d33",
                "#5f676f", "#6d28d9", "#1d2126", "#111111", "#c7b3ff", "polished_concrete"),
        [place("back", 3, "office_chair"), place("left", 5, "storage_cabinet"), place("left", 4, "stool")],
        [place("back", 4, "electrical_bench"), place("back", 2, "oscilloscope"),
         place("back", 0, "diagnostic_scanner"), place("left", 3, "wiring_station"),
         place("left", 1, "battery_tester"), place("left", 0, "electrical_cabinet"),
         place("right", 0, "battery_charger"), place("right", 2, "workbench"),
         place("right", 4, "parts_rack"), place("front", 0, "tool_cabinet")],
        _lighting(4200, 4800, 1.0, 0.45, 0.2, "#c7b3ff", 4),
        "Dark technical studio with violet accents and low ambient light.")

_design("electrical_design_04", "electrical", 4, "Electrical Bay 4 — Workshop Grey & Orange",
        _finish("#4d5257", 0.5, 0.04, "#26292c", "#d9dee3", "#2b2f33", "#8e969d", "#34383c",
                "#98a1a8", "#ea580c", "#2e3338", "#181818", "#ffd5b0", "tile"),
        [place("back", 3, "workbench"), place("left", 5, "stool"), place("left", 4, "office_chair")],
        [place("back", 4, "diagnostic_scanner"), place("back", 2, "battery_tester"),
         place("back", 0, "electrical_bench"), place("left", 3, "oscilloscope"),
         place("left", 1, "battery_charger"), place("left", 0, "electrical_cabinet"),
         place("right", 0, "wiring_station"), place("right", 2, "storage_cabinet"),
         place("right", 4, "parts_rack"), place("front", 1, "tool_cabinet")],
        _lighting(4500, 5200, 1.15, 0.55, 0.28, "#ffd5b0", 6),
        "Workshop grey with orange accents on a tiled floor.")

# --- mechanical repair -------------------------------------------------------
_design("mechanical_design_01", "mechanical", 1, "Mechanical Bay 1 — Heavy Repair Grey",
        _finish("#40464c", 0.55, 0.05, "#1f2429", "#aeb6bd", "#22272c", "#7a838b", "#2e343a",
                "#8d959c", "#b91c1c", "#262b30", "#151515", "#d6e4f0", "polished_concrete"),
        [place("back", 0, "workbench"), place("left", 5, "stool"), place("left", 4, "parts_rack")],
        [bay("two_post_lift"), bay("transmission_jack", 0.0, 0.4),
         place("back", 4, "tool_cabinet"), place("back", 2, "engine_hoist"),
         place("back", 1, "parts_rack"), place("left", 2, "engine_stand"),
         place("left", 1, "workbench"), place("right", 0, "storage_cabinet"),
         place("right", 2, "tool_cabinet"), place("front", 1, "workbench")],
        _lighting(5000, 5800, 1.15, 0.55, 0.26, "#d6e4f0", 6),
        "Heavy repair grey with a polished concrete floor and a red accent.")

_design("mechanical_design_02", "mechanical", 2, "Mechanical Bay 2 — Steel Workshop Blue",
        _finish("#333b44", 0.45, 0.06, "#182430", "#6f93b5", "#1b2530", "#70849a", "#24303c",
                "#93b4d1", "#1d4ed8", "#1e2833", "#141414", "#bcdcff", "epoxy"),
        [place("back", 0, "parts_rack"), place("left", 5, "workbench"), place("left", 4, "office_chair")],
        [bay("two_post_lift"), bay("engine_hoist", 2.4, 2.2),
         place("back", 4, "engine_stand"), place("back", 2, "tool_cabinet"),
         place("back", 1, "workbench"), place("left", 2, "parts_rack"),
         place("left", 0, "storage_cabinet"), place("right", 0, "workbench"),
         place("right", 4, "tool_cabinet"), place("front", 0, "tool_cabinet")],
        _lighting(5400, 6000, 1.1, 0.55, 0.3, "#bcdcff", 6),
        "Steel blue workshop with a blue two-post lift and cool white lighting.")

_design("mechanical_design_03", "mechanical", 3, "Mechanical Bay 3 — Competition Red",
        _finish("#3a3a3a", 0.5, 0.07, "#1a1a1a", "#d9d9d9", "#1f1f1f", "#8a8a8a", "#2b2b2b",
                "#9a9a9a", "#dc2626", "#262626", "#141414", "#ffd9d0", "epoxy"),
        [place("back", 0, "stool"), place("left", 5, "workbench"), place("left", 4, "parts_rack")],
        [bay("two_post_lift"), bay("transmission_jack", 0.0, 0.4),
         place("back", 4, "tool_cabinet"), place("back", 2, "engine_stand"),
         place("back", 1, "parts_rack"), place("left", 2, "engine_hoist"),
         place("left", 1, "storage_cabinet"), place("right", 0, "workbench"),
         place("right", 2, "parts_rack"), place("front", 1, "workbench")],
        _lighting(4600, 5200, 1.1, 0.5, 0.24, "#ffd9d0", 4),
        "Competition red accents on a neutral grey shell with a red two-post lift.")

_design("mechanical_design_04", "mechanical", 4, "Mechanical Bay 4 — Rally Sand",
        _finish("#5c5647", 0.6, 0.03, "#2a2721", "#cbbd9d", "#2f2b23", "#8d8574", "#3a352c",
                "#a89f88", "#ca8a04", "#332f26", "#1a1a1a", "#ffe9b8", "polished_concrete"),
        [place("back", 0, "workbench"), place("left", 5, "stool"), place("left", 4, "parts_rack")],
        [bay("two_post_lift"), bay("engine_hoist", -2.4, 2.2),
         place("back", 4, "engine_stand"), place("back", 2, "tool_cabinet"),
         place("back", 1, "parts_rack"), place("left", 2, "workbench"),
         place("left", 0, "storage_cabinet"), place("right", 0, "engine_stand"),
         place("right", 2, "tool_cabinet"), place("front", 0, "workbench")],
        _lighting(4400, 5000, 1.05, 0.5, 0.25, "#ffe9b8", 4),
        "Rally sand palette: warm upper walls, concrete floor and amber accents.")

# --- tuning studio -----------------------------------------------------------
_design("tuning_design_01", "tuning", 1, "Tuning Studio 1 — Neon Black Studio",
        _finish("#1b1d21", 0.25, 0.12, "#101215", "#23262b", "#121418", "#4a5058", "#242830",
                "#5b6169", "#22d3ee", "#1c2024", "#0f0f0f", "#67e8f9", "polished_concrete"),
        [place("back", 0, "office_chair"), place("left", 5, "stool"), place("left", 4, "tyre_stack")],
        [bay("rolling_road"), place("back", 4, "dyno_console"),
         place("back", 2, "ecu_tuning_station"), place("left", 2, "wheel_display_rack"),
         place("left", 1, "body_kit_display"), place("left", 0, "spoiler_display"),
         place("right", 0, "exhaust_display"), place("right", 2, "light_tunnel_rig"),
         place("right", 4, "tyre_changer"), place("front", 1, "customization_bench")],
        _lighting(3600, 4600, 0.85, 0.35, 0.18, "#67e8f9", 6),
        "Neon black studio: glossy dark floor, cyan accent light and display racks on the walls.")

_design("tuning_design_02", "tuning", 2, "Tuning Studio 2 — White Performance Lab",
        _finish("#e6eaee", 0.2, 0.03, "#3c4650", "#f7f9fb", "#eef2f5", "#a7b2bc", "#3d4852",
                "#aab4be", "#0f766e", "#cfd6dd", "#1c1c1c", "#d8fff8", "epoxy"),
        [place("back", 0, "office_chair"), place("left", 5, "stool"), place("left", 4, "workbench")],
        [bay("rolling_road"), place("back", 4, "dyno_console"),
         place("back", 2, "ecu_tuning_station"), place("left", 2, "wheel_display_rack"),
         place("left", 0, "wheel_balancer"), place("right", 0, "exhaust_display"),
         place("right", 2, "light_tunnel_rig"), place("right", 4, "customization_bench"),
         place("front", 0, "body_kit_display"), place("front", 1, "spoiler_display")],
        _lighting(5600, 6000, 1.35, 0.65, 0.4, "#eaf6ff", 6),
        "Bright performance lab: white shell, teal accents, high ambient light.")

_design("tuning_design_03", "tuning", 3, "Tuning Studio 3 — Showroom Gloss",
        _finish("#22262c", 0.12, 0.2, "#15181c", "#3a4048", "#171a1f", "#9aa3ad", "#2b3037",
                "#b5bec8", "#f59e0b", "#1f2429", "#0d0d0d", "#ffe7a3", "epoxy"),
        [place("back", 0, "office_chair"), place("left", 5, "stool"), place("left", 4, "storage_cabinet")],
        [bay("rolling_road"), place("back", 2, "light_tunnel_rig"),
         place("back", 4, "ecu_tuning_station"), place("left", 2, "wheel_display_rack"),
         place("left", 1, "body_kit_display"), place("left", 0, "spoiler_display"),
         place("right", 0, "exhaust_display"), place("right", 2, "customization_bench"),
         place("right", 4, "wheel_balancer"), place("front", 1, "tyre_stack")],
        _lighting(4000, 4600, 1.0, 0.4, 0.2, "#ffe7a3", 6),
        "Showroom gloss: mirror-finish epoxy floor, chrome trim and warm spot lighting.")

_design("tuning_design_04", "tuning", 4, "Tuning Studio 4 — Motorsport Carbon & Red",
        _finish("#26282b", 0.3, 0.15, "#141618", "#3b3f45", "#15181b", "#6e757d", "#2d3137",
                "#8e959d", "#e11d48", "#1b1f23", "#0f0f0f", "#ffd5de", "polished_concrete"),
        [place("back", 0, "office_chair"), place("left", 5, "stool"), place("left", 4, "tyre_stack")],
        [bay("rolling_road"), place("back", 4, "dyno_console"),
         place("back", 2, "ecu_tuning_station"), place("left", 2, "wheel_display_rack"),
         place("left", 1, "spoiler_display"), place("left", 0, "exhaust_display"),
         place("right", 0, "body_kit_display"), place("right", 2, "light_tunnel_rig"),
         place("right", 4, "tyre_changer"), place("front", 0, "customization_bench")],
        _lighting(3800, 4400, 0.95, 0.4, 0.2, "#ffd5de", 6),
        "Carbon-and-red motorsport studio with a rolling road under the bay.")

# ------------------------------------------------------------- customization
# The 15 user-facing customization features. ``method`` says what the garage app
# does for it: ``recolor`` / ``material`` edit a material of a mesh the vehicle
# already has, ``component_swap`` replaces a mesh with a real GLB part from the
# asset library, ``component_add`` adds a real GLB part, and ``transform`` moves
# meshes the vehicle already has. Nothing is faked by a colour change alone.
CUSTOMIZATION_FEATURES: list[dict[str, Any]] = [
    {"feature_id": "body_paint", "name": "Body paint colour", "method": "recolor",
     "role": "body", "group": "paint",
     "note": "Sets the base colour of the vehicle's body material."},
    {"feature_id": "paint_finish", "name": "Metallic or matte finish", "method": "material",
     "role": "body", "group": "paint",
     "note": "Sets the metalness and roughness of the body material: metallic, satin or matte."},
    {"feature_id": "roof_colour", "name": "Roof colour", "method": "recolor",
     "role": "roof", "group": "paint",
     "note": "Recolours the roof mesh when the vehicle's GLB has a separate roof; a vehicle whose "
             "roof is part of the body mesh reports that instead of faking one."},
    {"feature_id": "mirror_colour", "name": "Mirror colour", "method": "recolor",
     "role": "mirror", "group": "paint",
     "note": "Recolours the mirror housings when the GLB has a separate mirror mesh."},
    {"feature_id": "window_tint", "name": "Window tint", "method": "material",
     "role": "glass", "group": "paint",
     "note": "Tints the glass material of the windows, windscreen and door glass the vehicle has."},
    {"feature_id": "wheel_replacement", "name": "Wheel replacement", "method": "component_swap",
     "role": "wheel", "group": "wheels",
     "note": "Replaces the vehicle's wheel meshes with a wheel rim or wheel set GLB from the library, "
             "scaled to the wheel the vehicle has and placed at its pivot."},
    {"feature_id": "tyre_replacement", "name": "Tyre replacement", "method": "component_swap",
     "role": "tire", "group": "wheels",
     "note": "Replaces the vehicle's tyre or wheel-and-tyre set with a tyre GLB from the library."},
    {"feature_id": "spoiler_installation", "name": "Spoiler installation", "method": "component_add",
     "role": "spoiler", "group": "body_kits",
     "note": "Adds a spoiler GLB at the rear of the vehicle, positioned from the vehicle bounds."},
    {"feature_id": "bumper_replacement", "name": "Front and rear bumper", "method": "component_add",
     "role": "bumper", "group": "body_kits",
     "note": "Adds a bumper GLB at the front or the rear of the vehicle, positioned from the "
             "vehicle bounds."},
    {"feature_id": "body_kit_installation", "name": "Body kit installation", "method": "component_add",
     "role": "skirt", "group": "body_kits",
     "note": "Adds side skirt and mud flap GLBs to the lower sides of the vehicle."},
    {"feature_id": "suspension_height", "name": "Suspension height", "method": "transform",
     "role": "body", "group": "stance",
     "note": "Lowers or raises the body meshes against the wheels: a visual stance change, not a "
             "measured suspension setting."},
    {"feature_id": "headlight_customization", "name": "Headlight colour", "method": "recolor",
     "role": "headlight", "group": "lights",
     "note": "Recolours the emissive of the headlight meshes the vehicle has."},
    {"feature_id": "taillight_customization", "name": "Taillight colour", "method": "recolor",
     "role": "taillight", "group": "lights",
     "note": "Recolours the emissive of the taillight meshes the vehicle has."},
    {"feature_id": "exhaust_customization", "name": "Exhaust", "method": "component_add",
     "role": "exhaust", "group": "exhaust",
     "note": "Adds an exhaust GLB at the rear underside of the vehicle."},
    {"feature_id": "interior_colour", "name": "Interior colour", "method": "recolor",
     "role": "interior", "group": "interior",
     "note": "Recolours the interior meshes (seats, dash, steering) the vehicle already has."},
]

# Which library category supplies the GLB options for each component-swap or add
# feature. The options themselves are read from ASSET_INDEX.json by build_garage.py.
FEATURE_LIBRARY: dict[str, dict[str, Any]] = {
    "wheel_replacement": {"library_category": "wheels", "keywords": ["wheel rim", "rim"],
                          "component_categories": ["Wheels_And_Tires"]},
    "tyre_replacement": {"library_category": "tires", "keywords": ["tire", "tyre"],
                         "component_categories": ["Wheels_And_Tires"]},
    "spoiler_installation": {"library_category": "spoilers", "keywords": ["spoiler", "rear wing"],
                             "component_categories": ["Exterior_Components"]},
    "bumper_replacement": {"library_category": "bumpers", "keywords": ["bumper"],
                           "component_categories": ["Exterior_Components"]},
    "body_kit_installation": {"library_category": "body_kits", "keywords": ["side skirt", "mud flap"],
                              "component_categories": ["Exterior_Components"]},
    "exhaust_customization": {"library_category": "exhausts", "keywords": ["exhaust", "muffler"],
                              "component_categories": ["Exhaust_System"]},
}

# Mesh-name role detection: a mesh is matched to a role only when its own name
# in the GLB says so. No mesh is renamed and no geometry is invented.
ROLE_PATTERNS: dict[str, list[str]] = {
    "roof": ["roofpanel", "roof_panel", "roofmesh", "roof"],
    "mirror": ["mirror"],
    "glass": ["window", "windshield", "windscreen", "glass"],
    "wheel": ["wheel", "rim"],
    "tire": ["tire", "tyre"],
    "headlight": ["headlight", "headlamp", "foglight", "turnsignal"],
    "taillight": ["taillight", "tail_light", "turnsignalsrear"],
    "interior": ["interior", "seat", "dash", "steering"],
    "body": ["body", "hood", "door", "fender", "panel", "tailgate", "boot", "trunk", "chassis"],
    "bumper": ["bumper"],
    "spoiler": ["spoiler", "wing"],
    "exhaust": ["exhaust", "muffler", "silencer"],
    "skirt": ["skirt", "sill"],
}

# Configurations the viewer can load straight from data/garage_environments.
GARAGE_ENVIRONMENT_ROOT = "data/garage_environments"


def equipment_ids_by_category(category: str) -> list[str]:
    """Equipment ids that belong to one equipment library folder, in a stable order."""
    return [key for key, value in EQUIPMENT.items() if value["subcategory"] == category]
