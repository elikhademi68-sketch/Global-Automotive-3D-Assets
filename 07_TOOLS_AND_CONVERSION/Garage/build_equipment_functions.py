#!/usr/bin/env python3
"""Phase 6.2: functional equipment specifications, the OBD interface point and
the evidence-based fitment field set.

Two things are built here and kept separate:

  data/garage/equipment_functions.json
      What each equipment item CAN do in the Garage, and what it cannot. A lift
      carries its support height and stroke; a tyre changer and a wheel balancer
      carry their interaction states; the OBD equipment carries an interface
      point for the separate OBD-II diagnostics project (a reference only, that
      project is not merged into this repository); the dyno carries its vehicle
      positioning specification. Every entry states whether its numbers were
      measured from a stored GLB or are a designed behaviour, and every entry
      says what is NOT simulated, so a visible GLB is never called operational.

  data/garage/fitment/evidence/index.json
      The documented vehicle-fitment evidence drop. Each entry names one vehicle,
      the field it documents (wheel bolt pattern, centre bore, wheel diameter,
      wheel width, offset ET, tyre size, suspension, brake clearance, OEM part
      reference) and the document that states it. Build_fitment reads this file:
      a documented value appears only when an entry carries a source URL, a
      source type, the applicable vehicle range and a verification status, and a
      field with no entry stays "unknown".

Writes also data/garage/fitment/specifications.json: the per-vehicle structured
specification (make, model, generation, model year, trim, wheel and brake
fields), where every field says documented or unknown and where its evidence
came from.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import garage_spec as spec  # noqa: E402

GENERATED_BY = "07_TOOLS_AND_CONVERSION/Garage/build_equipment_functions.py"
GARAGE_DATA = ROOT / "data" / "garage"
FITMENT_DIR = GARAGE_DATA / "fitment"
EVIDENCE = FITMENT_DIR / "evidence" / "index.json"
SOURCES = HERE / "garage_real_sources.json"

# Behaviour each equipment role has in the Garage. ``measured`` fields come from
# the stored GLB (or the generated part list); ``designed`` fields are a stated
# behaviour of the simulator, not a measurement of a real machine.
FUNCTIONS: dict[str, dict[str, Any]] = {
    "lifts_and_hoists": {
        "function": "lift",
        "capability": "moves the vehicle vertically and holds it for work underneath",
        "interaction": {"states": ["lowered", "raised"], "controlled_by": "the lift button in the "
                       "HUD", "safe_positioning": "the vehicle stays in the vehicle bay; the lift "
                       "does not move it sideways"},
        "lift_range_m": {"min": 0.0, "max_source": "the vehicle support height of the lift item in "
                                                   "this garage"},
        "measured_fields": ["support_height_m"],
        "designed_fields": ["raise_lower_state"],
        "not_simulated": ["hydraulic forces", "load capacity", "locking latches", "arm position"],
    },
    "tyre_service": {
        "function": "tyre_service",
        "capability": "tyre inflation, tyre and wheel swapping",
        "interaction": {"states": ["idle", "loaded", "spinning"], "controlled_by": "the "
                       "customization panel (wheel and tyre swap)"},
        "measured_fields": ["triangle_count", "dimensions_m"],
        "designed_fields": ["interaction_states"],
        "not_simulated": ["bead breaking", "balancing spin", "rim clamping", "tyre pressure"],
    },
    "electrical_diagnostics": {
        "function": "diagnostic",
        "capability": "measures electricity and reads fault codes at the bench",
        "interaction": {"states": ["off", "connected", "reading"]},
        "measured_fields": ["triangle_count", "dimensions_m"],
        "designed_fields": ["interaction_states", "obd_interface_point"],
        "obd_interface": {
            "port": "vehicle OBD-II socket (16-pin, in the cabin)",
            "vehicle_anchor": "interior_anchor attachment point",
            "connection": "a reference for the separate OBD-II diagnostics project; the diagnostics "
                          "system itself is not part of this repository and is not merged into it",
        },
        "not_simulated": ["electrical measurement", "fault code decoding", "live data"],
    },
    "battery_service": {
        "function": "battery_service",
        "capability": "charges and tests a battery",
        "interaction": {"states": ["off", "clamped", "charging"]},
        "measured_fields": ["triangle_count", "dimensions_m"],
        "designed_fields": ["interaction_states"],
        "not_simulated": ["charge current", "battery chemistry", "state of charge"],
    },
    "tool_storage": {
        "function": "storage",
        "capability": "holds tools in the bay",
        "interaction": {"states": ["closed", "open"]},
        "measured_fields": ["triangle_count", "dimensions_m"],
        "designed_fields": ["interaction_states"],
        "not_simulated": ["drawer motion", "inventory"],
    },
    "workbenches_and_tools": {
        "function": "workbench",
        "capability": "a working surface and hand tools",
        "interaction": {"states": ["idle", "in_use"]},
        "measured_fields": ["triangle_count", "dimensions_m"],
        "designed_fields": ["interaction_states"],
        "not_simulated": ["tool physics", "clamping"],
    },
    "dyno_and_tuning": {
        "function": "dyno",
        "capability": "measures power with the driven wheels on rollers",
        "interaction": {"states": ["idle", "vehicle_loaded", "measuring"]},
        "vehicle_positioning": {
            "anchor": "the vehicle bay origin [0, 0, 0] with the forward axis of the vehicle along "
                      "the rollers",
            "support_height_m": 0.33,
            "tie_down_points": "two, either side of the rollers",
            "note": "a positioning specification for the simulator, not a measured rolling-road "
                    "installation",
        },
        "measured_fields": ["triangle_count", "dimensions_m", "support_height_m"],
        "designed_fields": ["interaction_states", "vehicle_positioning"],
        "not_simulated": ["roller torque", "power measurement", "tie-down straps"],
    },
    "lighting": {
        "function": "lighting",
        "capability": "lights the bay",
        "interaction": {"states": ["off", "on"]},
        "measured_fields": ["triangle_count", "dimensions_m"],
        "designed_fields": ["interaction_states"],
        "not_simulated": ["beam profile", "luminous output"],
    },
    "furniture": {
        "function": "furniture",
        "capability": "seats, storage and small bay items",
        "interaction": {"states": ["static"]},
        "measured_fields": ["triangle_count", "dimensions_m"],
        "designed_fields": [],
        "not_simulated": ["anything moving"],
    },
    "ventilation": {
        "function": "ventilation",
        "capability": "moves air in the bay",
        "interaction": {"states": ["off", "on"]},
        "measured_fields": ["triangle_count", "dimensions_m"],
        "designed_fields": ["interaction_states"],
        "not_simulated": ["airflow", "extraction"],
    },
    "oil_service": {
        "function": "fluid_service",
        "capability": "handles oil and other workshop fluids",
        "interaction": {"states": ["idle", "draining"]},
        "measured_fields": ["triangle_count", "dimensions_m"],
        "designed_fields": ["interaction_states"],
        "not_simulated": ["fluid flow", "oil volume"],
    },
    "air_and_pneumatics": {
        "function": "air_service",
        "capability": "compressed air and tyre inflation",
        "interaction": {"states": ["off", "running"]},
        "measured_fields": ["triangle_count", "dimensions_m"],
        "designed_fields": ["interaction_states"],
        "not_simulated": ["air pressure", "hose behaviour"],
    },
}

# The 16 professional categories Phase 6.2 asks for, and which storage slot an
# asset of that category lands in.
PROFESSIONAL_CATEGORIES = [
    ("two_post_lift", "Two-post hydraulic vehicle lift", "lifts_and_hoists"),
    ("four_post_lift", "Four-post vehicle lift", "lifts_and_hoists"),
    ("scissor_lift", "Scissor lift", "lifts_and_hoists"),
    ("motorcycle_lift", "Motorcycle lift", "lifts_and_hoists"),
    ("tyre_changer", "Tyre changing machine", "tyre_service"),
    ("wheel_balancer", "Wheel balancing machine", "tyre_service"),
    ("obd_scanner", "Professional OBD-II diagnostic scanner", "electrical_diagnostics"),
    ("oscilloscope", "Automotive oscilloscope and multimeter", "electrical_diagnostics"),
    ("battery_charger", "Battery analyzer and charger", "battery_service"),
    ("engine_crane", "Engine crane (shop hoist)", "lifts_and_hoists"),
    ("engine_stand", "Engine stand", "workbenches_and_tools"),
    ("dyno", "Rolling road / chassis dynamometer", "dyno_and_tuning"),
    ("wheel_alignment", "Wheel alignment equipment", "tyre_service"),
    ("brake_service", "Brake service equipment", "workbenches_and_tools"),
    ("ac_service", "Automotive AC recovery and charging station", "ventilation"),
    ("tool_cabinet", "Professional tool cabinet and workshop bench", "tool_storage"),
]

EVIDENCE_FIELDS = ["make", "model", "generation", "model_year", "trim", "wheel_bolt_pattern",
                   "centre_bore_mm", "wheel_diameter_in", "wheel_width_in", "offset_et_mm",
                   "tyre_size", "suspension_compatibility", "brake_clearance_mm",
                   "oem_part_references"]


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def _aliases() -> None:
    """Placeholder sub-categories use short names; they share the same function.

    The generated library stores ``electrical``, ``mechanical`` and ``tuning``;
    the acquired library stores ``electrical_diagnostics``,
    ``workbenches_and_tools`` and ``dyno_and_tuning``. Both names must resolve
    to the same behaviour, or a placeholder diagnostic item would silently lose
    its OBD interface point.
    """
    FUNCTIONS["electrical"] = FUNCTIONS["electrical_diagnostics"]
    FUNCTIONS["mechanical"] = FUNCTIONS["workbenches_and_tools"]
    FUNCTIONS["tuning"] = FUNCTIONS["dyno_and_tuning"]


_aliases()


def function_spec(item: dict[str, Any], source_type: str) -> dict[str, Any]:
    slot = str(item.get("slot") or item.get("subcategory"))
    template = FUNCTIONS.get(slot, FUNCTIONS["furniture"])
    spec_entry = {
        "asset_id": item["asset_id"],
        "name": item.get("name"),
        "slot": slot,
        "source_type": source_type,
        "function": template["function"],
        "capability": template["capability"],
        "interaction": template.get("interaction") or {"states": ["static"]},
        "measured_fields": template["measured_fields"],
        "designed_fields": template["designed_fields"],
        "not_simulated": template["not_simulated"],
        "operational_claim": "Declared behaviour of the simulator, not a validated simulation",
        "asset_evidence": {
            "glb": item.get("glb"),
            "dimensions_m": item.get("dimensions_m"),
            "triangle_count": item.get("triangle_count"),
            "sha256": item.get("sha256"),
        },
    }
    if item.get("vehicle_support_height_m") is not None:
        spec_entry["support_height_m"] = item["vehicle_support_height_m"]
        spec_entry["lift_range_m"] = {"min": 0.0, "max": item["vehicle_support_height_m"]}
    if template.get("vehicle_positioning"):
        spec_entry["vehicle_positioning"] = template["vehicle_positioning"]
    if template.get("obd_interface"):
        spec_entry["obd_interface"] = template["obd_interface"]
    for key in ("professional_category", "creator", "license"):
        if item.get(key):
            spec_entry[key] = item[key]
    return spec_entry


def build_functions() -> dict[str, Any]:
    placeholders = (load_json(GARAGE_DATA / "equipment.json") or {}).get("equipment") or []
    acquired = (load_json(GARAGE_DATA / "acquired" / "equipment.json") or {}).get("equipment") or []
    entries = [function_spec(item, "generated_placeholder") for item in placeholders]
    entries += [function_spec(item, "acquired_real_asset") for item in acquired]

    coverage: list[dict[str, Any]] = []
    for category_id, name, slot in PROFESSIONAL_CATEGORIES:
        real = [row for row in acquired if row.get("professional_category") == category_id]
        coverage.append({
            "category_id": category_id,
            "name": name,
            "slot": slot,
            "real_assets": [row["asset_id"] for row in real],
            "real_asset_count": len(real),
            "status": "real_asset_acquired" if real else "placeholder_or_none",
        })
    document = {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "note": "What every placed equipment item can do in the Garage: its function, its "
                "interaction states, which of its fields are measured, which are a designed "
                "behaviour, and what is NOT simulated. A visible GLB is never called operational: "
                "every entry states its operational_claim as a declared behaviour.",
        "count": len(entries),
        "real_asset_count": len(acquired),
        "placeholder_count": len(placeholders),
        "obd_interface_note": "The OBD interface is a reference point for the separate OBD-II "
                              "diagnostics project. That project is not part of this repository "
                              "and is not merged into the Garage.",
        "professional_categories": coverage,
        "entries": entries,
    }
    write_json(GARAGE_DATA / "equipment_functions.json", document)
    return document


def normalise_evidence_field(entry: dict[str, Any], field: str) -> dict[str, Any]:
    """A documented field only counts when it carries its own evidence."""
    value = entry.get(field)
    evidence = (entry.get("field_evidence") or {}).get(field) or {}
    record = {
        "value": value,
        "unit": entry.get("units", {}).get(field) if isinstance(entry.get("units"), dict) else None,
        "status": "unknown",
        "source_url": evidence.get("source_url"),
        "source_type": evidence.get("source_type"),
        "applicable_range": evidence.get("applicable_range"),
        "verification_status": evidence.get("verification_status") or "unverified",
        "confidence": evidence.get("confidence") or "none",
        "evidence_quality": evidence.get("evidence_quality") or "none",
    }
    complete = bool(value) and bool(evidence.get("source_url")) and bool(evidence.get("source_type")) \
        and bool(evidence.get("applicable_range"))
    if complete and record["verification_status"] in ("verified", "documented"):
        record["status"] = "documented"
    elif value:
        record["status"] = "recorded_without_full_evidence"
    return record


def build_evidence_and_specs() -> dict[str, Any]:
    evidence_doc = load_json(EVIDENCE)
    if not isinstance(evidence_doc, dict):
        evidence_doc = {
            "schema_version": "1.0",
            "generated_by": GENERATED_BY,
            "note": "The documented vehicle-fitment evidence drop. An entry documents one vehicle "
                    "field (make, model, generation, model year, trim, wheel bolt pattern, centre "
                    "bore, wheel diameter, wheel width, offset ET, tyre size, suspension "
                    "compatibility, brake clearance, OEM part reference) and names the document "
                    "that states it. No entry exists yet: every fitment field therefore stays "
                    "unknown rather than guessed.",
            "required_field_keys": ["value", "unit", "source_url", "source_type",
                                    "applicable_range", "verification_status", "confidence",
                                    "evidence_quality"],
            "entries": [],
        }
        write_json(EVIDENCE, evidence_doc)

    entries = evidence_doc.get("entries") or []
    vehicles = (load_json(GARAGE_DATA / "vehicles" / "index.json") or {}).get("vehicles") or []
    document_vehicles: list[dict[str, Any]] = []
    for summary in vehicles:
        detail = load_json(ROOT / str(summary.get("detail_path") or "")) or {}
        asset_id = str(summary.get("asset_id"))
        matched = [entry for entry in entries if str(entry.get("vehicle_asset_id")) == asset_id]
        fields: dict[str, Any] = {}
        for field in EVIDENCE_FIELDS:
            record = {"value": None, "status": "unknown", "source_url": None, "source_type": None,
                      "applicable_range": None, "verification_status": "unknown",
                      "confidence": "none", "evidence_quality": "none", "unit": None}
            for entry in matched:
                if entry.get(field):
                    record = normalise_evidence_field(entry, field)
                    break
            fields[field] = record
        # Identity fields can come from the vehicle record itself when that record
        # states them; they are still marked unknown when it does not.
        for field, source_key in (("make", "brand"), ("model", "vehicle_model")):
            if fields[field]["status"] == "unknown" and detail.get(source_key):
                fields[field] = {
                    "value": detail[source_key], "unit": None, "status": "recorded_in_repository",
                    "source_url": detail.get("source_url"), "source_type": "repository_vehicle_record",
                    "applicable_range": "this vehicle record only",
                    "verification_status": "recorded", "confidence": "medium",
                    "evidence_quality": "repository_metadata",
                }
        documented_fields = [name for name, row in fields.items() if row["status"] == "documented"]
        unknown_fields = [name for name, row in fields.items() if row["status"] == "unknown"]
        document_vehicles.append({
            "asset_id": asset_id,
            "name": detail.get("name"),
            "fields": fields,
            "documented_field_count": len(documented_fields),
            "unknown_field_count": len(unknown_fields),
            "documented_fields": documented_fields,
            "unknown_fields": unknown_fields,
            "evidence_entries": len(matched),
        })

    document = {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "note": "The structured, evidence-based fitment fields per vehicle. A field is 'documented' "
                "only when an evidence entry names its value, unit, source URL, source type, "
                "applicable range and a verified status; otherwise it stays 'unknown'. A geometric "
                "fitment match is never promoted to a confirmed fitment by this file.",
        "units": {"wheel_bolt_pattern": "pattern string, e.g. 5x114.3", "centre_bore_mm": "millimetres",
                  "wheel_diameter_in": "inches", "wheel_width_in": "inches",
                  "offset_et_mm": "millimetres", "tyre_size": "size string, e.g. 225/45 R18",
                  "brake_clearance_mm": "millimetres"},
        "evidence_entries": len(entries),
        "documents": len(vehicles),
        "vehicles_with_documented_fields": sum(1 for row in document_vehicles
                                               if row["documented_field_count"]),
        "confirmed_fitment_claimed": False,
        "vehicles": document_vehicles,
    }
    write_json(FITMENT_DIR / "specifications.json", document)
    return document


def main() -> int:
    functions = build_functions()
    specs = build_evidence_and_specs()
    covered = sum(1 for row in functions["professional_categories"] if row["real_asset_count"])
    print(f"equipment functions: {functions['count']} entries ({functions['real_asset_count']} real, "
          f"{functions['placeholder_count']} placeholder); professional categories with a real asset: "
          f"{covered}/{len(functions['professional_categories'])}; fitment specifications: "
          f"{specs['documents']} vehicles, {specs['evidence_entries']} evidence entries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
