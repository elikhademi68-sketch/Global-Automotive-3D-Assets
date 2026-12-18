#!/usr/bin/env python3
"""The mechanical system taxonomy used by the Phase 5.2 platform (Workstream B).

The Phase 5 assembly coverage maps whole component categories to ten systems
``engine, transmission, suspension, steering, chassis, braking, cooling,
electrical, body, hvac``.  That mapping cannot reach a part that sits inside a
category but belongs to another system: a differential and a drive shaft are
stored under ``Transmission_Components`` but they are drivetrain parts, and the
exhaust, fuel and fastener categories had no system at all.

This module adds the system dimension at the asset level: every stored component
asset is assigned to exactly one of the systems below by a documented rule, and
the rule that assigned it is recorded with the asset.  The assignment uses the
asset's own component category and its subcategory (which the Phase 4 builder
assigned by keyword on the component name) - never geometry, never a bounding
box, never a fitment claim.

A system assignment is a classification, not a mechanical assembly claim.
"""
from __future__ import annotations

# (system_id, title, categories, note)
SYSTEMS: list[tuple[str, str, list[str], str]] = [
    ("engine", "Engine", ["Engine_Components"],
     "Engine blocks, heads, rotating assembly, induction, engine ancillaries."),
    ("transmission", "Transmission", ["Transmission_Components"],
     "Gearboxes, clutches, torque converters and CVT parts. Differential and drive-shaft assets are drivetrain."),
    ("drivetrain", "Drivetrain", ["Transmission_Components"],
     "Differentials, final drive and drive shafts / CV joints / AWD conversions inside Transmission_Components."),
    ("suspension", "Suspension", ["Suspension_Components"], "Springs, dampers, arms, hubs and anti-roll bars."),
    ("steering", "Steering", ["Steering_Components"], "Steering racks, columns, wheels and linkage."),
    ("braking", "Braking", ["Braking_Components"], "Discs, calipers, pads, master cylinders and handbrake parts."),
    ("electrical", "Electrical", ["Electrical_Components", "Sensors_And_Electronics"],
     "Electrical parts, sensors and control electronics."),
    ("cooling", "Cooling", ["Cooling_System"], "Radiators, fans, coolant pumps and cooling ancillaries."),
    ("exhaust", "Exhaust", ["Exhaust_System"], "Headers, exhaust systems, mufflers and catalytic parts."),
    ("fuel", "Fuel", ["Fuel_System"], "Fuel tanks, pumps, filters, injectors and fuel rails."),
    ("hvac", "HVAC", ["HVAC_System"], "Heating, ventilation and air-conditioning parts."),
    ("body", "Body and interior", ["Exterior_Components", "Interior_Components", "Wheels_And_Tires"],
     "Body panels, glass, lights, interior parts, wheels and tyres."),
    ("chassis", "Chassis", ["Chassis_Components"], "Chassis frames, roll cages, shells, skid plates."),
    ("fasteners", "Fasteners", ["Fasteners_And_Small_Parts"], "Bolts, nuts, washers, clips, brackets, connectors."),
    ("workshop", "Workshop equipment", ["Workshop_Equipment"],
     "Workshop instruments and equipment (multimeter, air compressor, power box, cables, generator). Not a vehicle system part."),
]

SYSTEM_IDS: list[str] = [s[0] for s in SYSTEMS]
SYSTEM_TITLES: dict[str, str] = {s[0]: s[1] for s in SYSTEMS}
SYSTEM_CATEGORIES: dict[str, list[str]] = {s[0]: list(s[2]) for s in SYSTEMS}
SYSTEM_NOTES: dict[str, str] = {s[0]: s[3] for s in SYSTEMS}

# The category -> system default.  Every component category of the repository is
# in exactly one default system, so an asset always has a system even when no
# subcategory rule applies.  A system whose parts are carved out of another
# system's category (drivetrain, inside Transmission_Components) has no category
# default of its own: it is reached only by its subcategory overrides.
NO_CATEGORY_DEFAULT = {"drivetrain"}
CATEGORY_DEFAULT: dict[str, str] = {}
for _system, _title, _categories, _note in SYSTEMS:
    if _system in NO_CATEGORY_DEFAULT:
        continue
    for _category in _categories:
        if _category in CATEGORY_DEFAULT:
            raise SystemExit(f"category {_category} is in two systems")
        CATEGORY_DEFAULT[_category] = _system

# Subcategory overrides: a part stored in one category whose subcategory names a
# different system.  The rule id says which subcategory moved it.
SUBCATEGORY_OVERRIDE: dict[tuple[str, str], str] = {
    ("Transmission_Components", "differentials"): "drivetrain",
    ("Transmission_Components", "drive_shafts"): "drivetrain",
}

# Keyword table for the components inside an exploded assembly (Workstream C,
# semantic classification).  A component of a GLB carries only its node name;
# this table maps those names to a system.  It is a name classification with the
# matched word recorded, never a mechanical relationship.  The first matching
# rule in list order wins.
COMPONENT_NAME_RULES: list[tuple[str, str, list[str]]] = [
    ("drivetrain", "component_name_drivetrain", ["differential", "driveshaft", "drive_shaft", "cv joint", "axle"]),
    ("braking", "component_name_braking", ["brake", "caliper", "handbrake"]),
    ("steering", "component_name_steering", ["steering", "steer"]),
    ("suspension", "component_name_suspension", ["suspension", "spring", "shock", "strut", "coilover", "wishbone", "control arm"]),
    ("exhaust", "component_name_exhaust", ["exhaust", "muffler", "tailpipe", "catalyst"]),
    ("fuel", "component_name_fuel", ["fuel", "injector", "carburetor"]),
    ("cooling", "component_name_cooling", ["radiator", "coolant", "fan ", "fan_", "intercooler"]),
    ("hvac", "component_name_hvac", ["hvac", "blower", "condenser", "evaporator", "heater"]),
    ("electrical", "component_name_electrical", ["battery", "ecu", "wiring", "sensor", "light", "lamp", "headlight", "taillight", "indicator", "alternator", "starter"]),
    ("transmission", "component_name_transmission", ["gearbox", "gear", "clutch", "transmission"]),
    ("engine", "component_name_engine", ["engine", "piston", "crankshaft", "camshaft", "flywheel", "cylinder", "intake", "valve", "turbo"]),
    ("body", "component_name_body", ["body", "door", "glass", "window", "seat", "interior", "dashboard", "mirror", "bumper", "hood", "roof", "grille", "trim", "wheel", "tire", "tyre", "rim", "holo", "steering_wheel"]),
    ("chassis", "component_name_chassis", ["chassis", "frame", "roll cage", "shell", "plate", "floor"]),
    ("fasteners", "component_name_fasteners", ["bolt", "nut", "washer", "screw", "clip", "bracket", "connector", "rivet", "stud", "clamp"]),
]


def classify_asset(category: str, subcategory: str | None) -> dict[str, str | None]:
    """Assign one stored component asset to exactly one system, by its own record.

    Returns the system, the rule that decided it and the evidence text.  The
    subcategory override is checked first; otherwise the category default
    applies.  A category that no system names stays unassigned (system None).
    """
    category = str(category or "")
    subcategory = str(subcategory or "") or None
    if subcategory and (category, subcategory) in SUBCATEGORY_OVERRIDE:
        system = SUBCATEGORY_OVERRIDE[(category, subcategory)]
        return {"system": system, "rule_id": "subcategory_override",
                "matched_on": "subcategory",
                "evidence": f"category {category} with subcategory {subcategory} is a {SYSTEM_TITLES[system]} part"}
    if category in CATEGORY_DEFAULT:
        system = CATEGORY_DEFAULT[category]
        return {"system": system, "rule_id": "category_default",
                "matched_on": "category",
                "evidence": f"category {category} is mapped to the {SYSTEM_TITLES[system]} system"}
    return {"system": None, "rule_id": "unassigned", "matched_on": None,
            "evidence": f"category {category or 'unknown'} is mapped to no system"}


def classify_component_name(name: str) -> dict[str, str | None]:
    """Classify one component of an exploded assembly by its node name.

    Returns the system, the rule id and the matched word.  No match returns
    system None - a component is never assigned a system by guessing.
    """
    low = str(name or "").lower()
    for system, rule_id, words in COMPONENT_NAME_RULES:
        for word in words:
            if word in low:
                return {"system": system, "rule_id": rule_id, "matched_word": word}
    return {"system": None, "rule_id": "unclassified_component_name", "matched_word": None}
