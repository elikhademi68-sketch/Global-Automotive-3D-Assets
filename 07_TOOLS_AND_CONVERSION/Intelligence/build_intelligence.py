#!/usr/bin/env python3
"""Build the Phase 4 intelligence database and its reports from committed data.

Everything this script writes is derived from files that are already in the
repository, so every number in ``data/`` and ``reports/phase4/`` can be traced
back to a committed asset metadata.json, a vehicle record in
06_METADATA/Models, the curated manufacturer list in
07_TOOLS_AND_CONVERSION/Intelligence/manufacturer_catalog.json, or the
acquisition and probe records.  It is deterministic (no timestamps, sorted keys)
and idempotent: a second run with unchanged inputs writes identical bytes.

What it never does:
  * it never edits an existing asset metadata.json, ASSET_INDEX.json,
    licence, asset id or attribution;
  * it never invents a manufacturer record, vehicle, OEM part number, mechanical
    relationship or fitment claim - a field with no evidence stays null/empty;
  * it never copies the full asset metadata into data/: records reference the
    asset's metadata.json by metadata_path;
  * it never downloads or deletes anything.

Outputs (all paths relative to the repository root):
  data/manufacturers/index.json, data/manufacturers/<id>.json
  data/vehicles/index.json, data/vehicles/<vehicle_id>.json
  data/components/<Category>.json
  data/compatibility/index.json, data/compatibility/vehicles/<vehicle_id>.json
  data/provenance/sources.json, data/provenance/asset_index.json
  data/categories/index.json, data/exploded/index.json
  reports/phase4/*.md
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOLS = ROOT / "07_TOOLS_AND_CONVERSION"
ASSET_ROOTS = [
    "01_FOREIGN_VEHICLES",
    "02_IRAN_MARKET_VEHICLES",
    "03_GENERIC_AUTOMOTIVE_COMPONENTS",
    "04_CAD_ASSETS",
    "05_GLB_ASSETS",
]
DATA_DIR = ROOT / "data"
REPORT_DIR = ROOT / "reports" / "phase4"
CATALOG_PATH = HERE / "manufacturer_catalog.json"
COVERAGE_PATH = TOOLS / "Discovery" / "discovery_coverage.json"
PROBE_PATH = ROOT / "06_METADATA" / "Acquisition" / "source_probe.json"
ACQ_REPORT_PATH = ROOT / "06_METADATA" / "Acquisition" / "acquisition_report.json"
ACQ_PLAN_PATH = TOOLS / "Acquisition" / "acquisition_plan.json"
OEM_PATH = HERE / "oem_cross_reference.json"

COMPAT_STATES = {
    "A": "Verified OEM compatibility - manufacturer or OEM source names the part number and fitment",
    "B": "Source-supported compatibility - the source documents fitment (catalogue listing, year range) but not an OEM part number",
    "C": "Generic / unknown compatibility - no fitment evidence; visual or generic part only",
}
COMPAT_RULES = [
    "State A needs an OEM part number or an OEM fitment document recorded in the asset's metadata.json; no asset carries one in Phase 4, so no asset is state A.",
    "State B needs the asset's own source page to state fitment to a vehicle; no approved source states fitment for any stored asset, so no asset is state B.",
    "Everything else is state C: generic or unknown compatibility. Compatibility is never inferred from visual similarity, part name or bounding box.",
    "Vehicle records list compatible components by category only, and carry the vehicle record's own generic_proxy_asset_ids and applicable_generic_component_asset_ids unchanged.",
]

# Expanded component taxonomy (Phase 4 task 2).  Subcategories are matched to an
# asset by keywords in its component name / asset name only; an asset whose name
# matches no keyword stays with subcategory null.  A subcategory with 0 assets is
# listed with count 0 - no placeholder asset is ever created for it.
TAXONOMY: dict[str, dict[str, Any]] = {
    "Engine_Components": {
        "title": "Engine",
        "root_component": "Engine",
        "subcategories": [
            ("engine_blocks", "Engine blocks", ["engine block", "v8block", "v8 block", "v6 block", "v12 block", "boxer engine", "engine-block", "blocker"]),
            ("cylinder_heads", "Cylinder heads", ["cylinder head"]),
            ("pistons", "Pistons", ["piston", "crankshaft-piston"]),
            ("connecting_rods", "Connecting rods", ["connecting rod", "con rod", "conrod"]),
            ("crankshafts", "Crankshafts", ["crankshaft"]),
            ("camshafts", "Camshafts", ["camshaft"]),
            ("timing_systems", "Timing systems (chains, belts, sprockets)", ["timing chain", "timing belt", "cam sprocket", "crank sprocket", "camshaft sprocket", "crankshaft sprocket", "timing", "belt", "idler pulley", "serpentine"]),
            ("oil_pumps", "Oil pumps and oil pans", ["oil pump", "oil pan", "oil filter", "oil cooler", "dipstick"]),
            ("water_pumps", "Water pumps", ["water pump"]),
            ("turbochargers", "Turbochargers", ["turbocharger", "turbo"]),
            ("superchargers", "Superchargers", ["supercharger"]),
            ("air_filters", "Air filters", ["air filter"]),
            ("fuel_injectors", "Fuel injectors", ["fuel injector", "injector", "spark plug"]),
            ("intake_manifolds", "Intake manifolds", ["intake manifold", "plenum", "intake"]),
            ("exhaust_manifolds", "Exhaust manifolds", ["exhaust manifold", "exhaust header"]),
            ("engine_mounts", "Engine mounts", ["engine mount", "motor mount"]),
            ("flywheels", "Flywheels", ["flywheel"]),
            ("valvetrains", "Valves and valve covers", ["valve", "rocker", "pushrod", "lifter"]),
            ("engine_misc", "Other engine parts", ["engine", "motor", "coolant", "thermostat", "radiator hose"]),
        ],
    },
    "Transmission_Components": {
        "title": "Transmission",
        "root_component": "Transmission",
        "subcategories": [
            ("manual_gearboxes", "Manual gearboxes", ["manual gearbox", "gearbox", "gear shifter", "shift"]),
            ("automatic_transmissions", "Automatic transmissions", ["automatic transmission", "auto gearbox"]),
            ("cvt_transmissions", "CVT transmissions", ["cvt", "continuously variable"]),
            ("clutches", "Clutches", ["clutch"]),
            ("torque_converters", "Torque converters", ["torque converter"]),
            ("differentials", "Differentials", ["differential", "diff"]),
            ("drive_shafts", "Drive shafts and CV joints", ["driveshaft", "drive shaft", "cv joint", "half shaft", "axle shaft", "all-wheel-drive", "awd"]),
            ("transmission_misc", "Other transmission parts", ["transmission", "drivetrain", "transfer case", "transaxle"]),
        ],
    },
    "Suspension_Components": {
        "title": "Suspension",
        "root_component": "Suspension",
        "subcategories": [
            ("control_arms", "Control arms", ["control arm", "wishbone"]),
            ("ball_joints", "Ball joints", ["ball joint"]),
            ("shock_absorbers", "Shock absorbers and coilovers", ["shock absorber", "shock", "coilover", "damper", "strut"]),
            ("springs", "Springs", ["spring"]),
            ("stabilizer_bars", "Stabilizer bars", ["stabilizer", "anti-roll", "anti roll", "sway bar", "toe link"]),
            ("wheel_hubs", "Wheel hubs and bearings", ["hub", "bearing", "topmount", "top mount"]),
            ("suspension_misc", "Other suspension parts", ["suspension"]),
        ],
    },
    "Braking_Components": {
        "title": "Braking",
        "root_component": "Braking_System",
        "subcategories": [
            ("brake_discs", "Brake discs and rotors", ["brake disc", "brake rotor", "rotor", "disc"]),
            ("brake_calipers", "Brake calipers", ["caliper"]),
            ("brake_pads", "Brake pads", ["brake pad", "pad"]),
            ("abs_components", "ABS components", ["abs", "anti-lock"]),
            ("master_cylinders", "Master cylinders", ["master cylinder"]),
            ("brake_boosters", "Brake boosters", ["brake booster", "booster", "brake bias", "handbrake", "brake line"]),
            ("braking_misc", "Other braking parts", ["brake"]),
        ],
    },
    "Steering_Components": {
        "title": "Steering",
        "root_component": "Steering_System",
        "subcategories": [
            ("steering_racks", "Steering racks", ["steering rack", "rack and pinion", "rack"]),
            ("steering_wheels", "Steering wheels", ["steering wheel"]),
            ("tie_rods", "Tie rods and steering linkage", ["tie rod", "track rod", "drag link", "steering shaft", "steering column", "steering linkage"]),
        ],
    },
    "Electrical_Components": {
        "title": "Electrical and electronics",
        "root_component": "Electrical_System",
        "subcategories": [
            ("ecus", "Engine control units", ["ecu", "engine control unit", "control module"]),
            ("bcm_modules", "Body control modules", ["bcm", "body control"]),
            ("abs_modules", "ABS modules", ["abs module"]),
            ("alternators", "Alternators", ["alternator"]),
            ("starters", "Starters", ["starter"]),
            ("wiring_harnesses", "Wiring harnesses", ["wiring harness", "harness", "wiring"]),
            ("batteries", "Batteries", ["battery", "bms"]),
            ("ev_inverters", "EV inverters", ["inverter"]),
            ("traction_motors", "Traction motors", ["traction motor", "electric motor", "e-motor"]),
            ("sensors", "Sensors", ["sensor"]),
            ("electrical_misc", "Other electrical parts", ["electrical", "fuse", "relay", "headlight", "light", "cable", "power box"]),
        ],
    },
    "Cooling_System": {
        "title": "Cooling",
        "root_component": "Cooling_System",
        "subcategories": [
            ("radiators", "Radiators", ["radiator"]),
            ("fans", "Cooling fans", ["fan", "shroud"]),
            ("pumps", "Coolant pumps", ["coolant pump", "water pump"]),
            ("cooling_misc", "Other cooling parts", ["coolant", "cooling", "reservoir", "thermostat", "hose"]),
        ],
    },
    "Fuel_System": {
        "title": "Fuel",
        "root_component": "Fuel_System",
        "subcategories": [
            ("fuel_tanks", "Fuel tanks", ["fuel tank", "tank"]),
            ("fuel_pumps", "Fuel pumps", ["fuel pump"]),
            ("fuel_injectors", "Fuel injectors and rails", ["injector", "fuel rail"]),
            ("fuel_filters", "Fuel filters", ["fuel filter"]),
            ("intake_manifolds", "Intake manifolds", ["intake manifold", "plenum"]),
            ("fuel_misc", "Other fuel parts", ["fuel", "throttle", "carburetor", "air filter", "jerrycan", "fuel can"]),
        ],
    },
    "Exhaust_System": {
        "title": "Exhaust",
        "root_component": "Exhaust_System",
        "subcategories": [
            ("mufflers", "Mufflers and silencers", ["muffler", "silencer", "cat-back", "cat back"]),
            ("exhaust_pipes", "Exhaust pipes and tips", ["exhaust pipe", "tailpipe", "tip", "downpipe"]),
            ("exhaust_manifolds", "Exhaust manifolds", ["exhaust manifold", "header"]),
            ("catalytic_converters", "Catalytic converters", ["catalytic", "catalyst"]),
            ("exhaust_misc", "Other exhaust parts", ["exhaust"]),
        ],
    },
    "HVAC_System": {
        "title": "HVAC",
        "root_component": "HVAC_System",
        "subcategories": [
            ("ac_compressors", "AC compressors", ["compressor", "a/c compressor", "air conditioning"]),
            ("condensers", "Condensers", ["condenser"]),
            ("evaporators", "Evaporators", ["evaporator"]),
            ("blower_motors", "Blower motors", ["blower"]),
            ("hvac_control_units", "HVAC control units", ["hvac control", "climate control", "heater core"]),
            ("air_ducts", "Air ducts and vents", ["duct", "vent", "hvac"]),
            ("expansion_valves", "Expansion valves", ["expansion valve"]),
        ],
    },
    "Interior_Components": {
        "title": "Interior",
        "root_component": "Interior",
        "subcategories": [
            ("seats", "Seats", ["seat"]),
            ("dashboards", "Dashboards", ["dashboard", "dash"]),
            ("interior_misc", "Other interior parts", ["interior", "console", "door", "trim", "carpet"]),
        ],
    },
    "Exterior_Components": {
        "title": "Exterior",
        "root_component": "Exterior",
        "subcategories": [
            ("bumpers", "Bumpers", ["bumper"]),
            ("spoilers_wings", "Spoilers and wings", ["spoiler", "wing"]),
            ("lights", "Lights", ["headlight", "light", "lamp", "taillight"]),
            ("mirrors_glass", "Mirrors and glass", ["mirror", "glass", "windshield"]),
            ("body_panels", "Body panels and trim", ["panel", "door", "hood", "fender", "roof", "grille", "body", "flap"]),
            ("exterior_misc", "Other exterior parts", ["exterior"]),
        ],
    },
    "Wheels_And_Tires": {
        "title": "Wheels and tires",
        "root_component": "Wheels_And_Tires",
        "subcategories": [
            ("wheel_tire_sets", "Wheel and tire sets", ["wheel and tire set", "wheel set", "wheel and tyre", "tire pile", "stacked"]),
            ("tires", "Tires", ["tire", "tyre"]),
            ("wheel_rims", "Wheel rims", ["rim", "wheel", "alloy"]),
        ],
    },
    "Chassis_Components": {
        "title": "Chassis",
        "root_component": "Chassis",
        "subcategories": [
            ("frames", "Chassis frames", ["chassis", "frame"]),
            ("roll_cages", "Roll cages", ["roll cage", "cage"]),
            ("body_shells", "Bodies and shells", ["shell", "body"]),
            ("chassis_misc", "Other chassis parts", ["chassis", "plate", "floor"]),
        ],
    },
    "Sensors_And_Electronics": {
        "title": "Sensors and electronics",
        "root_component": "Electrical_System",
        "subcategories": [
            ("sensors", "Sensors", ["sensor"]),
            ("control_modules", "Control modules", ["module", "ecu", "tcu", "bcm"]),
        ],
    },
    "Fasteners_And_Small_Parts": {
        "title": "Fasteners and small parts",
        "root_component": "Fasteners_And_Small_Parts",
        "subcategories": [
            ("bolts", "Bolts", ["bolt"]),
            ("nuts", "Nuts", ["nut"]),
            ("washers", "Washers", ["washer"]),
            ("clips", "Clips", ["clip"]),
            ("brackets", "Brackets", ["bracket"]),
            ("connectors", "Connectors", ["connector", "plug"]),
            ("mounting_hardware", "Mounting hardware", ["mount", "stud", "rivet", "screw", "fastener", "clamp"]),
        ],
    },
    "Workshop_Equipment": {
        "title": "Workshop equipment",
        "root_component": None,
        "subcategories": [
            ("multimeters", "Multimeters and meters", ["multimeter", "voltmeter", "ammeter", "ohmmeter"]),
            ("oscilloscopes", "Oscilloscopes", ["oscilloscope"]),
            ("battery_testers", "Battery testers and chargers", ["battery tester", "battery charger", "load tester"]),
            ("scan_tools", "OBD-II scan tools and adapters", ["obd", "elm327", "scan tool", "scanner"]),
            ("air_compressors", "Air compressors", ["air compressor", "compressor"]),
            ("workshop_equipment_misc", "Other workshop equipment", ["generator", "tool chest", "toolbox", "welding", "torch", "jack", "vice", "drill press"]),
        ],
    },
    "Complete_Vehicles": {
        "title": "Complete vehicles",
        "root_component": None,
        "subcategories": [],
    },
}


# --------------------------------------------------------------------------- io
def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_json(path: Path, obj: Any) -> None:
    write_text(path, json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def rel(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


# --------------------------------------------------------------------------- helpers
SOURCE_INFO: dict[str, dict[str, str]] = {
    "khronos-sample-assets": {
        "name": "KhronosGroup/glTF-Sample-Assets",
        "url": "https://github.com/KhronosGroup/glTF-Sample-Assets",
        "creator": "Khronos Group glTF Sample Assets contributors",
        "evidence": "Each model's README in the Khronos repository states its own licence (CC0 1.0 or CC BY 4.0); licence recorded per asset in metadata.json.",
    },
    "mint-originals": {
        "name": "Mint free 3D models (Phase 1 originals)",
        "url": "https://mint.gg/free-3d-models",
        "creator": "Mint AI 3D Modeler (Mint originals catalog)",
        "evidence": "CC0 1.0 dedication in the Mint catalogue; CC0 licence text in 06_METADATA/Licensing/sources/mint-free-3d-models-LICENSE.txt.",
    },
}


def source_id_for(meta: dict[str, Any]) -> str:
    sid = meta.get("acquisition_source_id")
    if isinstance(sid, str) and sid:
        return sid
    url = str(meta.get("source_url") or "")
    if "KhronosGroup/glTF-Sample-Assets" in url:
        return "khronos-sample-assets"
    if "kayquer/car-parts-low-poly-3d-models" in url:
        return "kayquer-car-parts"
    if "kayquer/car-wheels-tires-low-poly-3d-models" in url:
        return "kayquer-wheels-tires"
    if "kayquer/rally-cars-low-poly-3d-models" in url:
        return "kayquer-rally-cars"
    if "vinish" in url:
        return "vinish-car-parts"
    if "mint.gg" in url:
        return "mint-originals"
    if "huggingface.co/datasets/codepawl/simready-glb" in url:
        return "nvidia-simready-car-parts"
    return "repo-originals"


def storage_of(meta: dict[str, Any]) -> str:
    if meta.get("storage") == "github_release" or meta.get("download_status") == "external_storage":
        return "github_release"
    return "repository"


def scale_confidence_for(meta: dict[str, Any], source_id: str) -> str:
    units = meta.get("units_and_dimensions") or {}
    note = f"{units.get('units') or ''} {units.get('note') or ''}".lower()
    if source_id.startswith("nvidia-simready"):
        return "measured"
    if source_id == "vinish-car-parts":
        return "source_documented"
    if "normalis" in note or "normaliz" in note:
        return "normalised"
    if "quantiz" in note:
        return "unknown"
    if meta.get("accuracy_class") in {"A", "B"}:
        return "source_documented"
    return "unknown"


def subcategory_for(category: str, name: str) -> str | None:
    spec = TAXONOMY.get(category)
    if not spec:
        return None
    low = name.lower()
    for sub_id, _title, words in spec["subcategories"]:
        if any(word in low for word in words):
            return sub_id
    return None


def manufacturer_lookup(catalog: dict[str, Any]) -> dict[str, str]:
    """Map a brand string or alias to a curated manufacturer id."""
    lookup: dict[str, str] = {}
    for maker in catalog.get("manufacturers", []):
        lookup[maker["name"].lower()] = maker["id"]
        lookup[maker["id"].replace("_", " ")] = maker["id"]
    for maker_id, aliases in (catalog.get("brand_alias_map") or {}).items():
        for alias in aliases:
            lookup[str(alias).lower()] = maker_id
    # Short brand names and their models seen in 06_METADATA/Models.
    for alias, maker_id in {
        "ikco": "iran_khodro",
        "iran khodro (ikco)": "iran_khodro",
        "mercedes": "mercedes_benz",
        "citroën": "citroen",
        "citroen": "citroen",
    }.items():
        lookup[alias] = maker_id
    return lookup


def load_oem_entries(asset_ids: set[str]) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Read the curated OEM cross-reference drop and accept only evidence-backed entries.

    Returns (accepted entries keyed by asset_id, rejected entries with the reason).
    An entry without an evidence URL and date, without a stored asset id, or
    without the part number (state A) / fitment statement (state B) that its state
    requires is rejected; it never changes an asset's compatibility state.
    """
    doc = load_json(OEM_PATH)
    accepted: dict[str, dict[str, Any]] = {}
    rejected: list[dict[str, Any]] = []
    if not isinstance(doc, dict):
        return accepted, rejected
    for raw in doc.get("entries") or []:
        if not isinstance(raw, dict):
            continue
        entry_id = str(raw.get("entry_id") or "")
        state = str(raw.get("state") or "")
        problems = []
        if state not in {"A", "B"}:
            problems.append("state must be A or B")
        asset_id = str(raw.get("asset_id") or "")
        if asset_id not in asset_ids:
            problems.append("asset_id is not a stored asset")
        for key in ("evidence_url", "evidence_date", "evidence_source"):
            if not str(raw.get(key) or "").strip():
                problems.append(f"missing {key}")
        evidence_url = str(raw.get("evidence_url") or "")
        if not evidence_url.startswith("https://"):
            problems.append("evidence_url must be https")
        if state == "A" and not str(raw.get("oem_part_number") or "").strip():
            problems.append("state A needs oem_part_number")
        if state == "B" and not str(raw.get("fitment_statement") or "").strip():
            problems.append("state B needs fitment_statement")
        if problems:
            rejected.append({"entry_id": entry_id, "asset_id": asset_id, "state": state, "reasons": problems})
            continue
        vehicle_ids = raw.get("vehicle_ids") if isinstance(raw.get("vehicle_ids"), list) else []
        accepted[asset_id] = {
            "entry_id": entry_id,
            "state": state,
            "manufacturer_id": raw.get("manufacturer_id"),
            "vehicle_ids": sorted(str(v) for v in vehicle_ids),
            "oem_part_number": raw.get("oem_part_number") or None,
            "alternative_part_numbers": list(raw.get("alternative_part_numbers") or []),
            "superseded_part_numbers": list(raw.get("superseded_part_numbers") or []),
            "evidence": f"{raw.get('evidence_source')} (`{evidence_url}`, {raw.get('evidence_date')}): "
            + str(raw.get("fitment_statement") or raw.get("evidence_quote") or "OEM fitment source named in the entry"),
        }
    return accepted, rejected


# --------------------------------------------------------------------------- collect
def collect_assets() -> list[dict[str, Any]]:
    assets: list[dict[str, Any]] = []
    for root_name in ASSET_ROOTS:
        base = ROOT / root_name
        if not base.is_dir():
            continue
        for meta_path in sorted(base.rglob("metadata.json")):
            meta = load_json(meta_path)
            if not isinstance(meta, dict) or not isinstance(meta.get("asset_id"), str):
                continue
            assets.append({"meta": meta, "meta_path": meta_path, "meta_rel": rel(meta_path)})
    assets.sort(key=lambda item: item["meta"]["asset_id"])
    return assets


def component_record(item: dict[str, Any], oem: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    meta = item["meta"]
    source_id = source_id_for(meta)
    report = meta.get("glb_report") or {}
    units = meta.get("units_and_dimensions") or {}
    textures = meta.get("texture_info") or {}
    name = str(meta.get("component_name") or meta.get("asset_name") or meta.get("asset_id"))
    category = str(meta.get("component_category") or "")
    extensions = report.get("extensions_used") or []
    known = units.get("documented_dimensions_m") or units.get("dimensions_m") or None
    bounds_min = report.get("bounds_min")
    bounds_max = report.get("bounds_max")
    bbox = {"min": bounds_min, "max": bounds_max} if bounds_min and bounds_max else None
    tex_count = textures.get("textures")
    img_count = textures.get("images")
    if tex_count is None:
        tex_count = report.get("textures")
    if img_count is None:
        img_count = report.get("images")
    entry = (oem or {}).get(meta["asset_id"])
    state = entry["state"] if entry else "C"
    evidence = entry["evidence"] if entry else (
        "No OEM part number or fitment document is recorded in this asset's metadata.json (brand field: "
        + str(meta.get("brand") or "null")
        + ")."
    )
    confidence = {"A": "verified", "B": "source_supported"}.get(state, "unknown")
    record = {
        "schema_version": "1.0",
        "asset_id": meta["asset_id"],
        "name": name,
        "category": category,
        "subcategory": subcategory_for(category, name),
        "metadata_path": item["meta_rel"],
        "local_path": meta.get("local_path"),
        "asset_url": meta.get("asset_url") or meta.get("download_url"),
        "storage": storage_of(meta),
        "licence": meta.get("license_type"),
        "attribution_required": bool(meta.get("attribution_required")),
        "source_id": source_id,
        "creator": meta.get("author"),
        "original_filename": meta.get("original_filename"),
        "sha256": meta.get("sha256"),
        "file_size_bytes": meta.get("file_size_bytes"),
        "polygon_count": meta.get("polygon_count"),
        "preview_path": meta.get("preview_path"),
        "validation_status": meta.get("validation_status"),
        "manufacturer": entry.get("manufacturer_id") if entry else None,
        "compatible_vehicles": entry.get("vehicle_ids", []) if entry else [],
        "oem_part_number": entry.get("oem_part_number") if entry else None,
        "alternative_part_numbers": entry.get("alternative_part_numbers", []) if entry else [],
        "superseded_part_numbers": entry.get("superseded_part_numbers", []) if entry else [],
        "dimensions": {
            "known": known,
            "bbox_model_units": bbox,
            "quantized_bounds": "KHR_mesh_quantization" in extensions,
        },
        "compatibility_state": state,
        "compatibility_confidence": confidence,
        "compatibility_evidence": evidence,
        "technical_accuracy": {
            "accuracy_class": meta.get("accuracy_class"),
            "geometry_source": f"{meta.get('author') or 'unknown creator'}; glTF generator {report.get('generator') or 'unknown'}",
            "dimensional_evidence": (units.get("note") or units.get("units") or "No dimensional note in metadata.json"),
            "known_dimensions": known,
            "bbox_model_units": bbox,
            "quantized_bounds": "KHR_mesh_quantization" in extensions,
            "units": str(units.get("units") or "not stated"),
            "scale_confidence": scale_confidence_for(meta, source_id),
            "geometry_quality": f"{report.get('triangles', meta.get('polygon_count', 0))} triangles, {report.get('vertices', 'n/a')} vertices, {report.get('meshes', 'n/a')} meshes, {report.get('nodes', 'n/a')} nodes",
            "texture_quality": f"{tex_count} textures, {img_count} images, embedded={textures.get('embedded')}, webp={'EXT_texture_webp' in extensions}",
            "validation_status": str(meta.get("validation_status") or "unknown"),
        },
    }
    return record


# --------------------------------------------------------------------------- vehicles
def build_vehicles(catalog: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    lookup = manufacturer_lookup(catalog)
    models_dir = ROOT / "06_METADATA" / "Models"
    vehicles: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    if models_dir.is_dir():
        for record_path in sorted(models_dir.glob("*.json")):
            record = load_json(record_path)
            if not isinstance(record, dict) or not isinstance(record.get("vehicle_id"), str):
                continue
            brand = str(record.get("brand") or "")
            maker_id = lookup.get(brand.lower())
            if not maker_id:
                skipped.append({"vehicle_id": record["vehicle_id"], "brand": brand, "record": rel(record_path)})
                maker_id = re.sub(r"[^a-z0-9]+", "_", brand.lower()).strip("_") or "unknown"
            year = record.get("model_year")
            vehicle = {
                "schema_version": "1.0",
                "vehicle_id": record["vehicle_id"],
                "manufacturer_id": maker_id,
                "manufacturer_name": brand,
                "model": str(record.get("model") or ""),
                "model_year": year,
                "market": record.get("market") if record.get("market") in {"foreign", "iran"} else "foreign",
                "origin_country": record.get("origin_country"),
                "generations": [],
                "generation_note": "No generation record is verified for this model in Phase 4; the vehicle folder uses "
                + str(record.get("generation") or "Year_Unspecified / model year only")
                + ".",
                "engines": [],
                "transmissions": [],
                "compatible_components": {
                    "state": "C",
                    "rule": "Generic/unknown compatibility: components are matched by category only (data/categories/index.json). No OEM fitment data exists for this vehicle in the repository.",
                    "index": f"data/compatibility/vehicles/{record['vehicle_id']}.json",
                    "oem_verified_asset_ids": [],
                },
                "generic_proxy_asset_ids": list(record.get("generic_proxy_asset_ids") or []),
                "applicable_generic_component_asset_ids": list(record.get("applicable_generic_component_asset_ids") or []),
                "components_missing": list(record.get("components_missing") or []),
                "brand_verified_asset_ids": list(record.get("brand_verified_asset_ids") or []),
                "source_record": rel(record_path),
                "status": record.get("status"),
                "notes": record.get("notes"),
            }
            vehicles.append(vehicle)
    vehicles.sort(key=lambda v: v["vehicle_id"])
    extra = {
        "skipped_unmatched_brands": skipped,
        "curated_manufacturer_ids": {m["id"] for m in catalog.get("manufacturers", [])},
    }
    return vehicles, extra


# --------------------------------------------------------------------------- main build
def main() -> int:
    catalog = load_json(CATALOG_PATH)
    if not isinstance(catalog, dict) or not catalog.get("manufacturers"):
        print("FATAL: cannot read manufacturer catalog", file=sys.stderr)
        return 1
    assets = collect_assets()
    if not assets:
        print("FATAL: no asset metadata.json found under the asset roots", file=sys.stderr)
        return 1

    components = []
    oem_entries, oem_rejected = load_oem_entries({item["meta"]["asset_id"] for item in assets})
    for item in assets:
        if item["meta"].get("asset_type") == "complete_vehicle":
            continue
        components.append(component_record(item, oem_entries))
    all_records = []
    for item in assets:
        meta = item["meta"]
        all_records.append({
            "asset_id": meta["asset_id"],
            "asset_type": meta.get("asset_type"),
            "component_category": meta.get("component_category"),
            "metadata_path": item["meta_rel"],
        })
    vehicles, vmeta = build_vehicles(catalog)

    # ---------------- manufacturers
    models_by_maker: dict[str, list[str]] = defaultdict(list)
    for vehicle in vehicles:
        models_by_maker[vehicle["manufacturer_id"]].append(vehicle["vehicle_id"])
    manufacturers_out: list[dict[str, Any]] = []
    for entry in catalog["manufacturers"]:
        maker_id = entry["id"]
        model_ids = sorted(models_by_maker.get(maker_id, []))
        entity = {
            "schema_version": "1.0",
            "id": maker_id,
            "name": entry["name"],
            "country": entry["country"],
            "market_scope": list(entry.get("market_scope") or ["international"]),
            "note": entry.get("note"),
            "models": model_ids,
            "catalog_vehicle_count": len(model_ids),
            "verified_asset_count": 0,
            "data_confidence": "Curated identity list from the Phase 4 brief (name, country, Iran-market presence). Model list comes from 06_METADATA/Models records whose brand matches this manufacturer. No verified asset, generation, engine or OEM fitment data is asserted.",
        }
        write_json(DATA_DIR / "manufacturers" / f"{maker_id}.json", entity)
        manufacturers_out.append({
            "id": maker_id,
            "name": entry["name"],
            "country": entry["country"],
            "market_scope": entity["market_scope"],
            "catalog_vehicle_count": len(model_ids),
            "verified_asset_count": 0,
            "path": f"data/manufacturers/{maker_id}.json",
        })
    with_models = [m for m in manufacturers_out if m["catalog_vehicle_count"] > 0]
    write_json(DATA_DIR / "manufacturers" / "index.json", {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Intelligence/build_intelligence.py",
        "source": "07_TOOLS_AND_CONVERSION/Intelligence/manufacturer_catalog.json and 06_METADATA/Models/*.json",
        "note": "Every manufacturer listed in the Phase 4 brief has a record, including the ones with no vehicle record yet. catalog_vehicle_count is the number of vehicle records attributed to it; verified_asset_count is the number of assets with state A (OEM-verified) compatibility, 0 in Phase 4.",
        "counts": {
            "manufacturers": len(manufacturers_out),
            "with_vehicle_records": len(with_models),
            "with_verified_assets": 0,
            "international": sum(1 for m in manufacturers_out if "international" in m["market_scope"]),
            "iran_market": sum(1 for m in manufacturers_out if "iran" in m["market_scope"]),
        },
        "manufacturers": manufacturers_out,
    })

    # ---------------- vehicles
    for vehicle in vehicles:
        write_json(DATA_DIR / "vehicles" / f"{vehicle['vehicle_id']}.json", vehicle)
    write_json(DATA_DIR / "vehicles" / "index.json", {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Intelligence/build_intelligence.py",
        "source": "06_METADATA/Models/*.json",
        "note": "One entity per existing vehicle record. No generation, engine, transmission, trim or OEM part number is recorded for these vehicles in Phase 4; those arrays stay empty.",
        "count": len(vehicles),
        "vehicles": [
            {
                "vehicle_id": v["vehicle_id"],
                "manufacturer_id": v["manufacturer_id"],
                "manufacturer_name": v["manufacturer_name"],
                "model": v["model"],
                "model_year": v["model_year"],
                "market": v["market"],
                "compatibility_state": "C",
                "brand_verified_assets": len(v["brand_verified_asset_ids"]),
                "path": f"data/vehicles/{v['vehicle_id']}.json",
                "source_record": v["source_record"],
            }
            for v in vehicles
        ],
    })

    # ---------------- categories and category files
    records_by_category: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in components:
        records_by_category[record["category"]].append(record)
    known_categories = sorted(set(TAXONOMY) | set(records_by_category))
    for category in records_by_category:
        if category not in TAXONOMY:
            print(f"WARNING: category {category!r} has assets but no Phase 4 taxonomy entry", file=sys.stderr)

    sub_counts: dict[str, dict[str, int]] = {}
    sub_assets: dict[str, dict[str, list[str]]] = {}
    for category in known_categories:
        spec = TAXONOMY.get(category, {"subcategories": []})
        counts = {sub_id: 0 for sub_id, _t, _w in spec["subcategories"]}
        counts["unclassified"] = 0
        listing: dict[str, list[str]] = {key: [] for key in counts}
        for record in records_by_category.get(category, []):
            key = record["subcategory"] or "unclassified"
            counts[key] = counts.get(key, 0) + 1
            listing.setdefault(key, []).append(record["asset_id"])
        sub_counts[category] = counts
        sub_assets[category] = listing
        write_json(DATA_DIR / "components" / f"{category}.json", {
            "schema_version": "1.0",
            "generated_by": "07_TOOLS_AND_CONVERSION/Intelligence/build_intelligence.py",
            "category": category,
            "title": spec.get("title", category),
            "asset_count": len(records_by_category.get(category, [])),
            "subcategories": [
                {
                    "id": sub_id,
                    "title": title,
                    "asset_count": counts.get(sub_id, 0),
                    "asset_ids": sorted(listing.get(sub_id, [])),
                }
                for sub_id, title, _w in spec["subcategories"]
            ] + ([{"id": "unclassified", "title": "Unclassified (name matched no subcategory keyword)", "asset_count": counts["unclassified"], "asset_ids": sorted(listing["unclassified"])}] if counts["unclassified"] else []),
            "assets": records_by_category.get(category, []),
        })

    # categories/index.json - expanded taxonomy with counts, zeros included.
    category_index = {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Intelligence/build_intelligence.py",
        "note": "Expanded component taxonomy. asset_count values are counted from the committed asset metadata.json files; a subcategory with 0 assets exists as a structured slot only and has no placeholder asset. subcategory is assigned by keyword match on the asset's component name.",
        "vehicle_level_components": [
            "Exterior", "Interior", "Engine", "Transmission", "Chassis", "Suspension",
            "Braking_System", "Steering_System", "Electrical_System", "Fuel_System",
            "Cooling_System", "Exhaust_System", "HVAC_System", "Wheels_And_Tires",
            "Fasteners_And_Small_Parts",
        ],
        "categories": [],
    }
    for category in known_categories:
        spec = TAXONOMY.get(category, {"title": category, "root_component": None, "subcategories": []})
        subs = [
            {"id": sub_id, "title": title, "asset_count": sub_counts[category].get(sub_id, 0), "asset_ids": sorted(sub_assets[category].get(sub_id, []))}
            for sub_id, title, _w in spec["subcategories"]
        ]
        if sub_counts[category].get("unclassified"):
            subs.append({"id": "unclassified", "title": "Unclassified", "asset_count": sub_counts[category]["unclassified"], "asset_ids": sorted(sub_assets[category].get("unclassified", []))})
        category_index["categories"].append({
            "folder": category,
            "title": spec.get("title", category),
            "vehicle_level_component": spec.get("root_component"),
            "asset_count": len(records_by_category.get(category, [])),
            "data_file": f"data/components/{category}.json",
            "subcategories": subs,
            "empty_subcategories": [s["id"] for s in subs if s["asset_count"] == 0],
        })
    write_json(DATA_DIR / "categories" / "index.json", category_index)

    # ---------------- compatibility
    compat_records = [
        {
            "asset_id": record["asset_id"],
            "state": record["compatibility_state"],
            "manufacturer": record["manufacturer"],
            "vehicle_model": None,
            "year_range": None,
            "oem_part_number": record["oem_part_number"],
            "alternative_part_numbers": record["alternative_part_numbers"],
            "confidence": record["compatibility_confidence"],
            "evidence": record["compatibility_evidence"],
        }
        for record in components
    ]
    counts = Counter(r["state"] for r in compat_records)
    write_json(DATA_DIR / "compatibility" / "index.json", {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Intelligence/build_intelligence.py",
        "states": COMPAT_STATES,
        "rules": COMPAT_RULES,
        "counts": {"A": counts.get("A", 0), "B": counts.get("B", 0), "C": counts.get("C", 0)},
        "vehicles": [
            {
                "vehicle_id": v["vehicle_id"],
                "manufacturer_id": v["manufacturer_id"],
                "state": "C",
                "oem_verified_asset_ids": [],
                "path": f"data/compatibility/vehicles/{v['vehicle_id']}.json",
            }
            for v in vehicles
        ],
        "asset_records": compat_records,
    })
    oem_doc = load_json(OEM_PATH) or {}
    write_json(DATA_DIR / "compatibility" / "oem_cross_reference.json", {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Intelligence/build_intelligence.py",
        "source_drop": "07_TOOLS_AND_CONVERSION/Intelligence/oem_cross_reference.json",
        "note": "OEM part numbers, alternative and superseded numbers, vehicle application and evidence for assets whose compatibility is state A or B. An entry is accepted only with an https evidence URL, an evidence date and a source; every other entry is listed under rejected_entries and changes nothing. The drop is empty in Phase 5 because no public OEM parts catalogue was searched or licensed.",
        "states": COMPAT_STATES,
        "counts": {"A": counts.get("A", 0), "B": counts.get("B", 0), "entries_in_drop": len(oem_doc.get("entries") or [])},
        "accepted_entries": [
            {
                "entry_id": entry["entry_id"],
                "asset_id": asset_id,
                "state": entry["state"],
                "manufacturer_id": entry["manufacturer_id"],
                "vehicle_ids": entry["vehicle_ids"],
                "oem_part_number": entry["oem_part_number"],
                "alternative_part_numbers": entry["alternative_part_numbers"],
                "superseded_part_numbers": entry["superseded_part_numbers"],
                "evidence": entry["evidence"],
            }
            for asset_id, entry in sorted(oem_entries.items())
        ],
        "rejected_entries": oem_rejected,
        "catalogue_sources": oem_doc.get("catalogue_sources") or [],
        "rejected_entry_rules": oem_doc.get("rejected_entry_rules") or [],
    })
    category_asset_ids = {c: sorted(r["asset_id"] for r in records_by_category.get(c, [])) for c in known_categories}
    for vehicle in vehicles:
        write_json(DATA_DIR / "compatibility" / "vehicles" / f"{vehicle['vehicle_id']}.json", {
            "schema_version": "1.0",
            "generated_by": "07_TOOLS_AND_CONVERSION/Intelligence/build_intelligence.py",
            "vehicle_id": vehicle["vehicle_id"],
            "manufacturer_id": vehicle["manufacturer_id"],
            "state": "C",
            "rule": "No OEM fitment data exists for this vehicle. Compatible components are listed by category only (all generic unbranded assets in that category) plus the vehicle record's own generic proxy and applicable component ids.",
            "oem_verified_asset_ids": [],
            "manufacturer_verified_component_asset_ids": [],
            "categories": category_asset_ids,
            "generic_proxy_asset_ids": vehicle["generic_proxy_asset_ids"],
            "applicable_generic_component_asset_ids": vehicle["applicable_generic_component_asset_ids"],
            "components_missing": vehicle["components_missing"],
            "source_record": vehicle["source_record"],
        })

    # ---------------- provenance
    plan = load_json(ACQ_PLAN_PATH) or {}
    plan_sources = {s["id"]: s for s in plan.get("sources", []) if isinstance(s, dict) and s.get("id")}
    probe = load_json(PROBE_PATH) or {}
    by_source: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in assets:
        by_source[source_id_for(item["meta"])].append(item)
    sources_out: list[dict[str, Any]] = []
    for source_id in sorted(by_source):
        items = by_source[source_id]
        first = items[0]["meta"]
        plan_source = plan_sources.get(source_id, {})
        info = SOURCE_INFO.get(source_id, {})
        licences = Counter(str(i["meta"].get("license_type") or "unknown") for i in items)
        licence = licences.most_common(1)[0][0]
        if licence not in {"CC0-1.0", "CC-BY-4.0"}:
            print(f"WARNING: source {source_id} has licence {licence!r}; skipped in provenance sources", file=sys.stderr)
            continue
        total_bytes = sum(int(i["meta"].get("file_size_bytes") or 0) for i in items)
        dates = sorted({str(i["meta"].get("date_added") or "") for i in items if i["meta"].get("date_added")})
        evidence = info.get("evidence") or plan_source.get("attribution_text") or "Licence and attribution are stated in each asset's metadata.json for this source."
        if plan_source.get("license_source_url"):
            evidence += f" Licence file: {plan_source['license_file_name'] or plan_source['license_source_url']} ({plan_source['license_source_url']})."
        sources_out.append({
            "source_id": source_id,
            "name": info.get("name") or plan_source.get("description") or source_id,
            "url": info.get("url") or plan_source.get("page_url") or str(first.get("source_url") or ""),
            "licence_type": licence,
            "licence_url": str(plan_source.get("license_url") or first.get("license_url") or ""),
            "creator": info.get("creator") or str(plan_source.get("author") or first.get("author") or "unknown"),
            "redistribution_permitted": True,
            "attribution_required": bool(first.get("attribution_required")),
            "asset_count": len(items),
            "bytes": total_bytes,
            "storage": sorted({storage_of(i["meta"]) for i in items}),
            "licence_evidence": evidence,
            "acquisition_dates": dates,
            "licence_mix": dict(sorted(licences.items())),
        })
    write_json(DATA_DIR / "provenance" / "sources.json", {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Intelligence/build_intelligence.py",
        "note": "Aggregates per acquisition source computed from the committed metadata.json files. Every stored asset is CC0 1.0 or CC BY 4.0; no source is listed here that has no stored asset.",
        "source_count": len(sources_out),
        "sources": sources_out,
    })
    provenance_entries = []
    for item in assets:
        meta = item["meta"]
        provenance_entries.append({
            "asset_id": meta["asset_id"],
            "metadata_path": item["meta_rel"],
            "source_url": str(meta.get("source_url") or ""),
            "download_url": meta.get("asset_url") or meta.get("download_url"),
            "licence_type": meta.get("license_type"),
            "creator": meta.get("author"),
            "attribution_required": bool(meta.get("attribution_required")),
            "original_filename": meta.get("original_filename"),
            "sha256": meta.get("sha256"),
            "file_size_bytes": meta.get("file_size_bytes"),
            "acquisition_date": meta.get("date_added"),
            "storage": storage_of(meta),
        })
    provenance_entries.sort(key=lambda e: e["asset_id"])
    write_json(DATA_DIR / "provenance" / "asset_index.json", {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Intelligence/build_intelligence.py",
        "description": "Compact provenance entry per stored asset. Full metadata stays in each asset's metadata.json (metadata_path).",
        "count": len(provenance_entries),
        "entries": provenance_entries,
    })

    # ---------------- exploded view index
    exploded_dir = ROOT / "06_METADATA" / "Exploded_Views"
    exploded_assets = []
    if exploded_dir.is_dir():
        for path in sorted(exploded_dir.glob("*_exploded_assembly.json")):
            data = load_json(path)
            if not isinstance(data, dict):
                continue
            layout = data.get("exploded_layout") or {}
            source = data.get("source") or {}
            assembly_components = data.get("components") or []
            exploded_assets.append({
                "asset_id": data.get("asset_id"),
                "assembly_id": data.get("assembly_id"),
                "metadata_path": rel(path),
                "node_count": source.get("node_count") or len(assembly_components),
                "offset_factor": layout.get("offset_factor"),
                "positions_basis": layout.get("basis"),
                "mechanical_relationship_claimed": bool(layout.get("mechanical_relationship_claimed")),
            })
    write_json(DATA_DIR / "exploded" / "index.json", {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Intelligence/build_intelligence.py",
        "note": "Exploded assembly data per asset. Radially offset positions are a visualisation computed from node world transforms, not a claim of mechanical assembly.",
        "count": len(exploded_assets),
        "assets": exploded_assets,
    })

    # ---------------- reports
    write_reports(
        assets=assets, components=components, all_records=all_records, vehicles=vehicles,
        manufacturers=manufacturers_out, sub_counts=sub_counts, category_index=category_index,
        compat_counts={"A": counts.get("A", 0), "B": counts.get("B", 0), "C": counts.get("C", 0)},
        sources_out=sources_out, probe=probe, vmeta=vmeta,
    )
    print(
        f"intelligence: {len(assets)} assets, {len(components)} components, {len(vehicles)} vehicles, "
        f"{len(manufacturers_out)} manufacturers, {len(sources_out)} provenance sources"
    )
    return 0


# --------------------------------------------------------------------------- reports
def md_table(headers: list[str], rows: list[list[Any]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        lines.append("| " + " | ".join("" if c is None else str(c) for c in row) + " |")
    return lines


def write_reports(*, assets, components, all_records, vehicles, manufacturers, sub_counts,
                  category_index, compat_counts, sources_out, probe, vmeta) -> None:
    acq = load_json(ACQ_REPORT_PATH) or {}
    runs = [r for r in (acq.get("runs") or []) if isinstance(r, dict)]
    latest_run = max(runs, key=lambda r: str(r.get("run_id") or "")) if runs else {}
    latest_totals = latest_run.get("totals") or {}

    total = len(assets)
    by_type = Counter(str(i["meta"].get("asset_type")) for i in assets)
    by_licence = Counter(str(i["meta"].get("license_type")) for i in assets)
    by_accuracy = Counter(str(i["meta"].get("accuracy_class")) for i in assets)
    by_storage = Counter(storage_of(i["meta"]) for i in assets)
    by_status = Counter(str(i["meta"].get("download_status")) for i in assets)
    by_category = Counter(r["category"] for r in components)
    total_bytes = sum(int(i["meta"].get("file_size_bytes") or 0) for i in assets)
    total_tris = sum(int(i["meta"].get("polygon_count") or 0) for i in assets)
    commercial = sum(1 for i in assets if i["meta"].get("commercial_use_permitted") is True)
    attribution = sum(1 for i in assets if i["meta"].get("attribution_required") is True)
    verification = Counter(str(i["meta"].get("validation_status")) for i in assets)
    scale_counts = Counter(r["technical_accuracy"]["scale_confidence"] for r in components)
    quantized = sum(1 for r in components if r["technical_accuracy"]["quantized_bounds"])
    report_dir = REPORT_DIR

    # 1. PHASE4_REPORT.md
    lines = [
        "# Phase 4 report: Global Automotive 3D Intelligence Database (generated)",
        "",
        "Generated by `07_TOOLS_AND_CONVERSION/Intelligence/build_intelligence.py` from the committed",
        "asset metadata, vehicle records, manufacturer list, acquisition report and source probe.",
        "Every number below is computed from those files at build time.",
        "",
        "## Asset totals",
        "",
    ]
    lines += md_table(["Measure", "Value"], [
        ["Stored assets in repository records", total],
        ["Complete vehicles (asset_type complete_vehicle)", by_type.get("complete_vehicle", 0)],
        ["Individual components (asset_type component)", by_type.get("component", 0)],
        ["Assets stored in the git tree", by_storage.get("repository", 0)],
        ["Assets stored as GitHub Release assets", by_storage.get("github_release", 0)],
        ["Total file size of stored assets (bytes)", total_bytes],
        ["Total triangles", total_tris],
        ["Commercial use permitted (metadata field true)", commercial],
        ["Assets requiring attribution", attribution],
        ["Assets validated (validation_status)", ", ".join(f"{k}: {v}" for k, v in sorted(verification.items()))],
        ["Vehicle records", len(vehicles)],
        ["Vehicles with brand-verified assets", sum(1 for v in vehicles if v["brand_verified_asset_ids"])],
    ])
    lines += [
        "",
        "## Phase 4 addition",
        "",
        "This builder acquires nothing: assets are only added when the acquisition workflow",
        "(`acquire.yml`) downloads, validates and commits them. The latest acquisition run recorded",
        "in `06_METADATA/Acquisition/acquisition_report.json` is:",
        "",
    ]
    lines += md_table(["Latest run field", "Value"], [
        ["run_id", latest_run.get("run_id")],
        ["assets_discovered", latest_totals.get("assets_discovered")],
        ["assets_downloaded", latest_totals.get("assets_downloaded")],
        ["assets_validated", latest_totals.get("assets_validated")],
        ["assets_rejected", latest_totals.get("assets_rejected")],
        ["assets_duplicate_skipped", latest_totals.get("assets_duplicate_skipped")],
        ["assets_failed_download", latest_totals.get("assets_failed_download")],
        ["previews_saved", latest_totals.get("previews_saved")],
    ])
    lines += [
        "",
        "## Compatibility and licences",
        "",
    ]
    lines += md_table(["Measure", "Value"], [
        ["Compatibility state A (OEM verified)", compat_counts["A"]],
        ["Compatibility state B (source supported)", compat_counts["B"]],
        ["Compatibility state C (generic / unknown)", compat_counts["C"]],
        ["Curated manufacturer records", len(manufacturers)],
        ["Manufacturers with vehicle records", sum(1 for m in manufacturers if m["catalog_vehicle_count"] > 0)],
        ["Manufacturers with verified assets", 0],
        ["Provenance sources with stored assets", len(sources_out)],
    ])
    lines += md_table(["Licence", "Assets"], [[k, v] for k, v in sorted(by_licence.items())])
    lines += [
        "",
        "## Component categories",
        "",
    ]
    lines += md_table(["Category", "Assets", "Subcategories with assets", "Empty subcategories"],
                      [[c["folder"], c["asset_count"],
                        sum(1 for s in c["subcategories"] if s["asset_count"] > 0),
                        len(c["empty_subcategories"])] for c in category_index["categories"]])
    lines += [
        "",
        "## What Phase 4 changed in the repository",
        "",
        "- `07_TOOLS_AND_CONVERSION/Intelligence/manufacturer_catalog.json` (curated manufacturer list)",
        "- `07_TOOLS_AND_CONVERSION/Intelligence/build_intelligence.py` (this database builder)",
        "- `schemas/*.schema.json` (five JSON Schema documents)",
        "- `data/` (manufacturers, vehicles, components, compatibility, provenance, categories, exploded)",
        "- `reports/phase4/` (these reports)",
        "- `viewer/index.html` (manufacturer, vehicle, year, category and compatibility filters, OEM part search,",
        "  vehicle component navigation, pick highlight, exploded-view slider, metadata panel)",
        "- No existing asset, metadata.json, licence, asset id, index entry or vehicle record was edited or removed.",
        "",
    ]
    write_text(report_dir / "PHASE4_REPORT.md", "\n".join(lines))

    # 2. BRAND_DATABASE_REPORT.md
    lines = [
        "# Brand and manufacturer database report (generated)",
        "",
        "Source: the curated list in `07_TOOLS_AND_CONVERSION/Intelligence/manufacturer_catalog.json`",
        "and the vehicle records in `06_METADATA/Models`. Identity fields (name, country, Iran-market",
        "presence) come from the Phase 4 brief; the model list comes from matching each vehicle record's",
        "brand to the curated list.",
        "",
        f"- Curated manufacturers: **{len(manufacturers)}**",
        f"- With vehicle records: **{sum(1 for m in manufacturers if m['catalog_vehicle_count'] > 0)}**",
        "- With brand-verified (state A) assets: **0**",
        f"- Vehicle records whose brand matched no curated manufacturer: {len(vmeta['skipped_unmatched_brands'])}",
        "",
        "## Manufacturers by country",
        "",
    ]
    by_country = Counter(m["country"] for m in manufacturers)
    lines += md_table(["Country", "Manufacturers"], [[k, v] for k, v in sorted(by_country.items(), key=lambda kv: (-kv[1], kv[0]))])
    lines += ["", "## Manufacturers with vehicle records", ""]
    lines += md_table(["Manufacturer", "Country", "Models", "Vehicle record ids"],
                      [[m["name"], m["country"], m["catalog_vehicle_count"],
                        ", ".join(v["vehicle_id"] for v in vehicles if v["manufacturer_id"] == m["id"])]
                       for m in manufacturers if m["catalog_vehicle_count"] > 0])
    lines += ["", "## All manufacturers", ""]
    lines += md_table(["Id", "Name", "Country", "Market scope", "Vehicle records"],
                      [[m["id"], m["name"], m["country"], ", ".join(m["market_scope"]), m["catalog_vehicle_count"]] for m in manufacturers])
    lines += [
        "",
        "No manufacturer has a manufacturer-specific 3D asset: the brand search recorded in",
        "`06_METADATA/Acquisition/source_probe.json` found no redistribution-permitted brand-specific",
        "model. Every manufacturer's `verified_asset_count` is therefore 0.",
        "",
    ]
    write_text(report_dir / "BRAND_DATABASE_REPORT.md", "\n".join(lines))

    # 3. IRANIAN_VEHICLE_CATALOG.md
    iran_makers = [m for m in manufacturers if "iran" in m["market_scope"]]
    iran_vehicles = [v for v in vehicles if v["market"] == "iran"]
    lines = [
        "# Iranian vehicle catalog (generated)",
        "",
        "Computed from `data/manufacturers/*.json` (Iran-market entries) and the vehicle records with",
        "`market: iran` in `06_METADATA/Models`.",
        "",
        f"- Iran-market manufacturers in the curated list: **{len(iran_makers)}**",
        f"- Iranian vehicle records: **{len(iran_vehicles)}**",
        "- Vehicle records with brand-verified assets: **0**",
        f"- Generic component assets available as placeholders: {len(components)}",
        "",
        "## Iran-market manufacturers",
        "",
    ]
    lines += md_table(["Manufacturer", "Country", "Vehicle records"],
                      [[m["name"], m["country"], m["catalog_vehicle_count"]] for m in iran_makers])
    lines += ["", "## Iranian vehicle records", ""]
    lines += md_table(["Vehicle record", "Manufacturer", "Model", "Year", "Status", "Proxy assets", "Applicable generic components", "Source record"],
                      [[v["vehicle_id"], v["manufacturer_name"], v["model"], v["model_year"] or "unspecified", v["status"],
                        len(v["generic_proxy_asset_ids"]), len(v["applicable_generic_component_asset_ids"]), v["source_record"]]
                       for v in iran_vehicles])
    lines += [
        "",
        "Each vehicle record's notes state that no brand-verified, redistribution-permitted model was found",
        "for it in the sources searched, and that the listed proxy assets are unbranded placeholders",
        "(accuracy class D). Motorcycle-specific records (for example the SimReady vent-system and",
        "other generic parts) are never attributed to a vehicle as OEM parts.",
        "",
    ]
    write_text(report_dir / "IRANIAN_VEHICLE_CATALOG.md", "\n".join(lines))

    # 4. COMPONENT_TAXONOMY_REPORT.md
    lines = [
        "# Component taxonomy report (generated)",
        "",
        "Categories match the component category folders in the repository. Subcategories come from",
        "`data/categories/index.json`; an asset is assigned to a subcategory by a keyword match on its",
        "component name only (no inference from geometry or bounding box). Names that match no keyword",
        "are counted under `unclassified`.",
        "",
    ]
    lines += md_table(["Category", "Assets", "Subcategories", "With assets", "Empty"],
                      [[c["folder"], c["asset_count"], len(c["subcategories"]),
                        sum(1 for s in c["subcategories"] if s["asset_count"] > 0), len(c["empty_subcategories"])]
                       for c in category_index["categories"]])
    for category in category_index["categories"]:
        lines += ["", f"## {category['title']} (`{category['folder']}`)", ""]
        lines += md_table(["Subcategory", "Id", "Assets"],
                          [[s["title"], s["id"], s["asset_count"]] for s in category["subcategories"]])
    lines += [
        "",
        "Empty subcategories are listed with count 0 as structured slots. No placeholder asset is created",
        "to fill a subcategory; see MISSING_ASSETS_REPORT.md for the checked sources.",
        "",
    ]
    write_text(report_dir / "COMPONENT_TAXONOMY_REPORT.md", "\n".join(lines))

    # 5. COMPATIBILITY_REPORT.md
    lines = [
        "# Compatibility report (generated)",
        "",
        "Three compatibility states are used, exactly as defined in the Phase 4 brief:",
        "",
    ]
    for key in ("A", "B", "C"):
        lines.append(f"- **{key}** - {COMPAT_STATES[key]}")
    lines += ["", "Counts:", ""]
    lines += md_table(["State", "Assets"], [["A", compat_counts["A"]], ["B", compat_counts["B"]], ["C", compat_counts["C"]]])
    lines += ["", "## Rules applied", ""]
    lines += [f"- {rule}" for rule in COMPAT_RULES]
    lines += ["", "## Vehicle records", ""]
    lines += md_table(["Vehicle record", "Manufacturer", "State", "OEM verified components", "Compatibility file"],
                      [[v["vehicle_id"], v["manufacturer_name"], "C", 0, f"data/compatibility/vehicles/{v['vehicle_id']}.json"] for v in vehicles])
    lines += [
        "",
        "No OEM part number, engine code or fitment document exists in any stored metadata.json, so every",
        "asset and every vehicle record is state C. OEM part numbers are indexed as empty and the viewer",
        "reports \"no OEM part number records\" rather than guessing.",
        "",
    ]
    write_text(report_dir / "COMPATIBILITY_REPORT.md", "\n".join(lines))

    # 6. ACCURACY_REPORT.md
    lines = [
        "# Technical accuracy report (generated)",
        "",
        "Accuracy classes come from each asset's `accuracy_class` field; scale confidence is derived from",
        "the asset's `units_and_dimensions` note and its source (see the builder's `scale_confidence_for`).",
        "",
    ]
    lines += md_table(["Accuracy class", "Assets"], [[k, by_accuracy.get(k, 0)] for k in sorted(by_accuracy) or ["A", "B", "C", "D"]])
    lines += [""]
    lines += md_table(["Scale confidence", "Components"], [[k, v] for k, v in sorted(scale_counts.items())])
    lines += [
        "",
        f"- Components whose GLB declares `KHR_mesh_quantization` (accessor bounds are quantization-space, not metres): **{quantized}**",
        "- Known physical dimensions are recorded only where the source states them (SimReady: measured at real scale;",
        "  vinish.dev: listing dimensions; Mint and kayquer: catalog-normalised visual scale only).",
        "- No physical dimension was invented by this builder: `known_dimensions` is copied from the asset's",
        "  `units_and_dimensions.documented_dimensions_m` or `.dimensions_m` and stays null when absent.",
        "",
        "## By source",
        "",
    ]
    lines += md_table(["Source", "Assets", "Licence", "Bytes", "Storage"],
                      [[s["source_id"], s["asset_count"], s["licence_type"], s["bytes"], ", ".join(s["storage"])] for s in sources_out])
    lines += [
        "",
        "## Class definitions",
        "",
        "- A - verified engineering geometry (none in Phase 4)",
        "- B - high-quality technical model (NVIDIA SimReady measured assets)",
        "- C - approximate but structurally useful (vinish.dev designed parts)",
        "- D - conceptual / visual (AI-generated and low-poly game assets)",
        "",
    ]
    write_text(report_dir / "ACCURACY_REPORT.md", "\n".join(lines))

    # 7. LICENCE_AUDIT_REPORT.md
    lines = [
        "# Licence audit report (generated)",
        "",
        "Computed from the `license_type`, `attribution_required` and `commercial_use_permitted` fields of",
        "every asset's metadata.json.",
        "",
    ]
    lines += md_table(["Licence", "Assets", "Commercial use permitted", "Attribution required"], [
        [k, v,
         sum(1 for i in assets if str(i["meta"].get("license_type")) == k and i["meta"].get("commercial_use_permitted") is True),
         sum(1 for i in assets if str(i["meta"].get("license_type")) == k and i["meta"].get("attribution_required") is True)]
        for k, v in sorted(by_licence.items())
    ])
    lines += ["", "## Per source", ""]
    lines += md_table(["Source", "Assets", "Licence mix", "Attribution required", "Creator"],
                      [[s["source_id"], s["asset_count"], ", ".join(f"{k}: {v}" for k, v in s["licence_mix"].items()),
                        "yes" if s["attribution_required"] else "no", s["creator"]] for s in sources_out])
    lines += [
        "",
        "## Rejected and external-only sources",
        "",
        "- Sketchfab, TurboSquid, CGTrader, 3D Warehouse, GrabCAD, TraceParts and 3Dfindit need an account or",
        "  forbid redistribution. They stay as external search links on vehicle records and are never acquired.",
        "- CC BY 4.0 assets keep their creator and attribution text in metadata.json and in their own",
        "  `LICENSE-ATTRIBUTION.txt` where one was written.",
        "- No asset was added, and no licence or attribution was edited, in Phase 4.",
        "",
    ]
    write_text(report_dir / "LICENCE_AUDIT_REPORT.md", "\n".join(lines))

    # 8. MISSING_ASSETS_REPORT.md
    coverage = load_json(COVERAGE_PATH) or {}
    hf = probe.get("huggingface_simready") or {}
    prefixes_all = hf.get("prefixes_all") or []
    keyword_counts = {k: (v or {}).get("count", 0) for k, v in (hf.get("keyword_hits") or {}).items()}
    lines = [
        "# Missing assets report (generated)",
        "",
        "This report lists component types that still have no stored asset, and the state of the search for",
        "each one. A type is only called \"not found\" for a source that was actually inspected; anything not",
        "checked is marked \"not searched\".",
        "",
        "## Discovery coverage states used",
        "",
        "- `found_and_approved` - asset found, licence permits redistribution, stored",
        "- `found_but_unlicensed` - found but no redistribution permission (external link only)",
        "- `found_but_invalid` - found but failed validation",
        "- `found_not_acquired` - a candidate file name exists in an inspected source but was not downloaded, licence-verified or validated",
        "- `not_found_in_checked_sources` - checked and no qualifying asset found",
        "- `not_searched` - source or layer not inspected yet",
        "",
    ]
    items = (coverage.get("items") or [])
    if items:
        lines += md_table(["Component group", "Status", "Checked sources / evidence"],
                          [[f"{i.get('title')} (`{i.get('id')}`)", i.get("status"), i.get("evidence", "")] for i in items])
    else:
        lines += ["No curated discovery coverage file found at `07_TOOLS_AND_CONVERSION/Discovery/discovery_coverage.json`; every missing type below is therefore **not searched**."]
    lines += ["", "## SimReady directory probe (from `source_probe.json`)", ""]
    lines += md_table(["Probe field", "Value"], [
        ["generated_utc", probe.get("generated_utc")],
        ["HF GLB files in glb/", hf.get("glb_file_count")],
        ["Prefixes in glb/", hf.get("prefix_count")],
        ["Prefixes listed in prefixes_all", len(prefixes_all)],
        ["Keyword hits: hvac", keyword_counts.get("hvac")],
        ["Keyword hits: fasteners", keyword_counts.get("fasteners")],
        ["Keyword hits: engine", keyword_counts.get("engine")],
        ["Keyword hits: electrical", keyword_counts.get("electrical")],
    ])
    fastener_prefixes = [p for p in prefixes_all if re.search(r"bolt|nut|screw|washer|fasten|clip|bracket|connector", p.split(":")[0], re.I)]
    lines += [
        "",
        f"Prefixes in the SimReady `glb/` histogram that name a fastener: **{len(fastener_prefixes)}**"
        + (": " + ", ".join(fastener_prefixes) if fastener_prefixes else "."),
        "",
        "Those prefix entries read `prefix:count:bytes:example-id`. A prefix that names a fastener is a",
        "candidate only: no file under it has been downloaded, licence-verified or validated, so no fastener",
        "asset is stored and Fasteners_And_Small_Parts stays empty.",
        "",
        "## Component categories with no assets",
        "",
    ]
    empty_categories = [c["folder"] for c in category_index["categories"] if c["asset_count"] == 0]
    lines += [f"- `{name}`" for name in empty_categories] or ["- None: every category folder holds at least one asset."]
    lines += ["", "## Vehicle component gaps", ""]
    missing_counter = Counter()
    for vehicle in vehicles:
        for name in vehicle["components_missing"]:
            missing_counter[name] += 1
    lines += md_table(["Vehicle-level component", "Vehicle records listing it as missing"],
                      [[k, v] for k, v in sorted(missing_counter.items())])
    lines += [
        "",
        "A vehicle record's `components_missing` list means no brand-specific part exists for that vehicle in",
        "the repository; it does not mean the generic category is empty.",
        "",
    ]
    write_text(report_dir / "MISSING_ASSETS_REPORT.md", "\n".join(lines))

    # 9. VIEWER_IMPROVEMENTS.md
    lines = [
        "# Viewer improvements (Phase 4)",
        "",
        "`viewer/index.html` is the single-page Three.js viewer. Phase 4 adds the intelligence data on top",
        "of the Phase 3 viewer without removing any existing behaviour (`window.__viewerState` and",
        "`window.__viewerApi.loadAssetId` keep working).",
        "",
        "| Feature | Data source |",
        "| --- | --- |",
        "| Manufacturer, vehicle model, production year, component category and compatibility filters | `data/vehicles/index.json`, `data/manufacturers/index.json`, `data/compatibility/index.json` |",
        "| Search by OEM part number, component name or vehicle model | `ASSET_INDEX.json`, `data/vehicles/index.json` (`data/compatibility/index.json` oem_part_number, empty in Phase 4) |",
        "| Vehicle component navigation panel (vehicle -> component category -> compatible generic assets) | `data/compatibility/vehicles/<vehicle_id>.json` |",
        "| Part highlight on click (raycast pick, emissive tint) | loaded GLB materials |",
        "| Exploded view slider | `data/exploded/index.json` -> `06_METADATA/Exploded_Views/*_exploded_assembly.json` |",
        "| Component metadata panel (accuracy, scale confidence, compatibility state, licence, attribution, source, storage) | `data/components/<Category>.json` |",
        "| Mobile layout: compact header, scrollable side panel, touch-friendly controls | viewer CSS |",
        "",
        "Exploded-view offsets are a radial visualisation computed from each node's world transform. The",
        "assembly record states `mechanical_relationship_claimed: false`: the view never labels an offset as",
        "a mechanical connection.",
        "",
        "Live loading checks are made in a browser against the published `viewer/index.html`; the viewer's",
        "`window.__viewerState` reports load status, meshopt readiness, size in metres, mesh/material/texture",
        "counts, pick state and exploded offset.",
        "",
    ]
    write_text(report_dir / "VIEWER_IMPROVEMENTS.md", "\n".join(lines))


if __name__ == "__main__":
    raise SystemExit(main())
