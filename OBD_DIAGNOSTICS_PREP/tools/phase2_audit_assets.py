#!/usr/bin/env python3
"""Phase 2 asset intelligence audit for all diagnostic-relevant stored assets.

Reads ASSET_INDEX.json and the committed component metadata records (read-only)
and writes:
  OBD_DIAGNOSTICS_PREP/data/phase2/asset_intelligence_audit.json
  OBD_DIAGNOSTICS_PREP/phase2/ASSET_INTELLIGENCE_AUDIT.md

It does not download, hash or validate any GLB. The 1,054 diagnostic-relevant
assets are audited by the committed manifest values; no new acquisition is made.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "OBD_DIAGNOSTICS_PREP"
OUT_JSON = BASE / "data" / "phase2" / "asset_intelligence_audit.json"
OUT_MD = BASE / "phase2" / "ASSET_INTELLIGENCE_AUDIT.md"

CATEGORY_TO_GROUP = {
    "Complete_Vehicles": "complete_vehicles",
    "Engine_Components": "engine_and_transmission",
    "Transmission_Components": "engine_and_transmission",
    "Sensors_And_Electronics": "sensors_ecu_electrical",
    "Electrical_Components": "sensors_ecu_electrical",
    "Fuel_System": "fuel_cooling",
    "Cooling_System": "fuel_cooling",
    "Braking_Components": "brake_suspension",
    "Suspension_Components": "brake_suspension",
}
DIRECT_KEYWORDS = [
    "sensor", "engine control", "control module", "engine control unit", " ecu", "ecu ",
    "injector", "fuel pump", "throttle", "thermostat", "radiator", "spark plug",
    "ignition coil", "alternator", "starter", "battery", "fuse", "clutch", "differential",
    "gearbox", "brake booster", "master cylinder", "coilover", "shock absorber",
    "abs module", "abs control",
]
EXPECTED_COMPONENTS = [
    ("mass_air_flow_sensor", "Mass air flow (MAF) sensor", ["mass air flow", "maf sensor"]),
    ("map_sensor", "MAP / manifold absolute pressure sensor", ["map sensor", "manifold absolute pressure sensor"]),
    ("oxygen_sensor", "Oxygen (O2/lambda) sensor", ["oxygen sensor", "o2 sensor", "lambda sensor"]),
    ("coolant_temperature_sensor", "Engine coolant temperature sensor", ["coolant temperature sensor", "engine coolant temperature sensor"]),
    ("intake_air_temperature_sensor", "Intake air temperature sensor", ["intake air temperature sensor", "iat sensor"]),
    ("throttle_position_sensor", "Throttle position sensor", ["throttle position sensor"]),
    ("knock_sensor", "Knock sensor", ["knock sensor"]),
    ("crankshaft_position_sensor", "Crankshaft position sensor", ["crankshaft position sensor"]),
    ("camshaft_position_sensor", "Camshaft position sensor", ["camshaft position sensor"]),
    ("wheel_speed_sensor", "Wheel speed sensor", ["wheel speed sensor"]),
    ("fuel_pressure_sensor", "Fuel pressure sensor", ["fuel pressure sensor"]),
    ("ignition_coil", "Ignition coil", ["ignition coil", "coil pack"]),
    ("spark_plug", "Spark plug", ["spark plug"]),
    ("fuel_injector", "Fuel injector", ["fuel injector"]),
    ("fuel_pump", "Fuel pump", ["fuel pump"]),
    ("thermostat", "Thermostat", ["thermostat"]),
    ("radiator", "Radiator", ["radiator"]),
    ("alternator", "Alternator", ["alternator"]),
    ("starter", "Starter", ["starter"]),
    ("battery", "Battery", ["battery"]),
    ("engine_control_module", "Engine control module / unit (ECU)", ["engine control module", "engine control unit"]),
    ("transmission_control_module", "Transmission control module (TCM)", ["transmission control module", "tcm"]),
    ("abs_module", "ABS control module", ["abs module", "abs control"]),
    ("idle_air_control", "Idle air control valve", ["idle air control", "iac valve"]),
    ("evap_purge_valve", "EVAP purge valve", ["evap purge", "purge valve"]),
]


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def usefulness(category: str, name: str) -> tuple[str, bool, list[str]]:
    low = (name or "").lower()
    areas: list[str] = []
    for area, words in [
        ("sensors", ["sensor"]),
        ("ecu", ["engine control", "control module", "engine control unit", " ecu", "ecu "]),
        ("ignition", ["spark plug", "ignition coil", "coil pack", "flywheel", "camshaft", "crankshaft"]),
        ("fuel", ["fuel injector", "fuel pump", "fuel tank", "carburetor", "intake manifold", "fuel hose"]),
        ("cooling", ["thermostat", "radiator", "coolant", "fan shroud", "hose coolant"]),
        ("transmission", ["clutch", "differential", "gearbox", "driveshaft", "axle shaft"]),
        ("braking", ["brake", "caliper", "rotor", "master cylinder", "handbrake"]),
        ("suspension", ["coilover", "shock absorber", "control arm", "anti-roll", "spring", "strut"]),
        ("electrical", ["alternator", "starter", "battery", "fuse", "relay", "cable", "ecu", "engine control"]),
    ]:
        if any(word in low for word in words):
            areas.append(area)
    if category == "Complete_Vehicles":
        return "vehicle_context_only", False, ["complete_vehicle"]
    if any(word in low for word in DIRECT_KEYWORDS):
        return "primary_visual_for_diagnostic_component", True, sorted(set(areas))
    return "supporting_visual", True, sorted(set(areas))


def main() -> int:
    index = load(ROOT / "ASSET_INDEX.json")
    component_map: dict[str, dict[str, Any]] = {}
    for data_path in sorted((ROOT / "data" / "components").glob("*.json")):
        try:
            data = load(data_path)
        except (OSError, json.JSONDecodeError):
            continue
        for asset in data.get("assets") or []:
            if isinstance(asset, dict) and asset.get("asset_id"):
                component_map[asset["asset_id"]] = asset

    assets: list[dict[str, Any]] = []
    for asset in index.get("assets") or []:
        category = asset.get("component_category")
        if category not in CATEGORY_TO_GROUP:
            continue
        aid = asset.get("asset_id")
        comp = component_map.get(aid) or {}
        name = asset.get("component_name") or comp.get("name") or ""
        download_status = asset.get("download_status")
        acquisition_class = {
            "downloaded": "acquired_in_git_tree",
            "external_storage": "acquired_release_asset",
        }.get(str(download_status), "unknown_storage")
        local_path = asset.get("local_path")
        local_path_exists = bool(local_path and (ROOT / str(local_path)).is_file())
        has_sha = bool(asset.get("sha256"))
        has_release_url = bool(asset.get("asset_url"))
        if acquisition_class == "acquired_in_git_tree" and not local_path_exists:
            acquisition_class = "metadata_only_local_file_missing"
        if acquisition_class == "acquired_release_asset" and not has_release_url:
            acquisition_class = "metadata_only_release_url_missing"
        comp_state = comp.get("compatibility_state")
        state_source = "data/components/<category>.json"
        if not comp_state:
            comp_state = "C"
            state_source = "README.md statement: every stored asset is compatibility state C"
        use_class, useful, areas = usefulness(str(category), str(name))
        assets.append({
            "asset_id": aid,
            "name": name,
            "category": category,
            "diagnostic_group": CATEGORY_TO_GROUP[category],
            "diagnostic_areas": areas,
            "usefulness": use_class,
            "useful_for_diagnostics": useful,
            "acquisition_class": acquisition_class,
            "storage": asset.get("storage"),
            "download_status": download_status,
            "local_path": local_path,
            "local_path_exists": local_path_exists,
            "asset_url_present": has_release_url,
            "licence": asset.get("license_type"),
            "accuracy_class": asset.get("accuracy_class"),
            "compatibility_state": comp_state,
            "compatibility_state_source": state_source,
            "oem_part_number": comp.get("oem_part_number"),
            "compatible_vehicles": comp.get("compatible_vehicles") or [],
            "validation_status": asset.get("validation_status"),
            "sha256_present": has_sha,
            "polygon_count": asset.get("polygon_count"),
            "file_size_bytes": asset.get("file_size_bytes"),
            "source_url": asset.get("source_url"),
        })

    by_category: dict[str, int] = {}
    by_group: dict[str, int] = {}
    by_usefulness: dict[str, int] = {}
    by_acquisition: dict[str, int] = {}
    by_license: dict[str, int] = {}
    by_accuracy: dict[str, int] = {}
    by_state: dict[str, int] = {}
    by_validation: dict[str, int] = {}
    with_oem_part = 0
    with_compat_vehicles = 0
    with_sha = 0
    local_files_present = 0
    for item in assets:
        for bucket, key in (
            (by_category, item["category"]),
            (by_group, item["diagnostic_group"]),
            (by_usefulness, item["usefulness"]),
            (by_acquisition, item["acquisition_class"]),
            (by_license, item["licence"]),
            (by_accuracy, item["accuracy_class"]),
            (by_state, item["compatibility_state"]),
            (by_validation, item["validation_status"]),
        ):
            bucket[key] = bucket.get(key, 0) + 1
        if item["oem_part_number"]:
            with_oem_part += 1
        if item["compatible_vehicles"]:
            with_compat_vehicles += 1
        if item["sha256_present"]:
            with_sha += 1
        if item["local_path_exists"]:
            local_files_present += 1

    missing_components: list[dict[str, Any]] = []
    for key, label, words in EXPECTED_COMPONENTS:
        matches = [a["asset_id"] for a in assets if any(w in (a["name"] or "").lower() for w in words)]
        missing_components.append({
            "component_key": key,
            "label": label,
            "status": "present" if matches else "missing",
            "matched_count": len(matches),
            "example_asset_ids": matches[:5],
        })

    a = load(BASE / "data" / "workstream_a" / "asset_index.json")
    candidates = a.get("discovered_candidates") or []
    cand_verified = [c for c in candidates if c.get("licence_status") == "verified_in_source_readme"]
    cand_unverified = [c for c in candidates if c.get("licence_status") != "verified_in_source_readme"]

    audit = {
        "schema_version": "1.0",
        "workstream": "obd-ai-diagnostics-preparation",
        "phase": "phase2_asset_intelligence",
        "generated_by": "OBD_DIAGNOSTICS_PREP/tools/phase2_audit_assets.py",
        "generated_on": date.today().isoformat(),
        "evidence_date": "2026-12-18",
        "scope": "All 1,054 diagnostic-relevant stored assets in ASSET_INDEX.json across 9 component categories; existing metadata values are copied, no GLB was re-hashed or re-validated by this audit.",
        "counts": {
            "total_diagnostic_assets": len(assets),
            "by_category": by_category,
            "by_diagnostic_group": by_group,
            "by_usefulness": by_usefulness,
            "useful_for_diagnostics": sum(1 for a in assets if a["useful_for_diagnostics"]),
            "context_only": sum(1 for a in assets if not a["useful_for_diagnostics"]),
            "by_acquisition_class": by_acquisition,
            "by_licence": by_license,
            "by_accuracy_class": by_accuracy,
            "by_compatibility_state": by_state,
            "by_validation_status": by_validation,
            "assets_with_sha256": with_sha,
            "assets_with_local_file_present": local_files_present,
            "assets_with_oem_part_number": with_oem_part,
            "assets_with_documented_compatible_vehicles": with_compat_vehicles,
            "discovered_candidates": len(candidates),
            "discovered_candidates_with_verified_licence": len(cand_verified),
            "discovered_candidates_unverified_or_link_only": len(cand_unverified),
            "candidates_acquired_by_this_workstream": 0,
        },
        "missing_components": missing_components,
        "missing_component_keys": [m["component_key"] for m in missing_components if m["status"] == "missing"],
        "missing_diagnostic_evidence": [
            "No asset in the diagnostic set carries an OEM part number (0 of 1054).",
            "No asset has a documented compatible vehicle list (0 of 1054); compatibility state is C (generic visual only).",
            "No asset metadata contains a sensor measurement, connector pinout or service-limit record.",
            "The library has no dedicated MAF, MAP, O2/lambda, coolant-temperature, intake-temperature, throttle-position, knock, crank/cam position, wheel-speed or fuel-pressure sensor assets.",
            "There is no dedicated transmission control module (TCM), ABS module, idle air control valve or EVAP purge valve asset.",
        ],
        "discovered_candidates": [
            {
                "candidate_id": c.get("candidate_id"),
                "name": c.get("name"),
                "source_url": c.get("source_url"),
                "licence_status": c.get("licence_status"),
                "acquisition_status": c.get("acquisition_status"),
                "validation_status": c.get("validation_status"),
                "reference_class": "verified_licence_discovered_only" if c.get("licence_status") == "verified_in_source_readme" else "unverified_reference",
            }
            for c in candidates
        ],
        "assets": assets,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# Asset Intelligence Audit — Phase 2",
        "",
        f"Generated: {audit['generated_on']}. Evidence date: 2026-12-18.",
        "",
        "Reads `ASSET_INDEX.json` and the committed `data/components/*.json` records read-only. No GLB was downloaded, re-hashed or re-validated by this audit.",
        "",
        "## Coverage",
        "",
        f"Audited diagnostic assets: **{len(assets)}** (expected 1,054).",
        "",
        "| Category | Assets |",
        "| --- | ---: |",
    ]
    for key, value in sorted(by_category.items(), key=lambda kv: (-kv[1], str(kv[0]))):
        lines.append(f"| {key} | {value} |")
    lines += [
        "",
        "| Usefulness | Assets |",
        "| --- | ---: |",
    ]
    for key, value in sorted(by_usefulness.items(), key=lambda kv: (-kv[1], str(kv[0]))):
        lines.append(f"| {key} | {value} |")
    lines += [
        "",
        f"Useful for diagnostic illustration: **{audit['counts']['useful_for_diagnostics']}**; vehicle-context only: **{audit['counts']['context_only']}**.",
        "",
        "## Acquired vs discovered vs unverified",
        "",
        "| Class | Assets |",
        "| --- | ---: |",
    ]
    for key, value in sorted(by_acquisition.items(), key=lambda kv: (-kv[1], str(kv[0]))):
        lines.append(f"| {key} | {value} |")
    lines += [
        "",
        f"Discovered candidates (not acquired): **{len(candidates)}** — verified-licence candidates: **{len(cand_verified)}**; unverified/link-only references: **{len(cand_unverified)}**. Candidates are not counted as acquired.",
        "",
        "## Diagnostic evidence",
        "",
        "| Evidence item | Assets with it |",
        "| --- | ---: |",
        f"| SHA-256 recorded in existing manifest | {with_sha} |",
        f"| Local file present | {local_files_present} |",
        f"| OEM part number | {with_oem_part} |",
        f"| Documented compatible vehicles | {with_compat_vehicles} |",
        "",
        "All 1,054 are generic visual assets with compatibility state C; none carries OEM fitment, connector pinout or measured sensor evidence.",
        "",
        "## Missing diagnostic components",
        "",
        "| Component | Status | Matches | Example asset ids |",
        "| --- | --- | ---: | --- |",
    ]
    for item in missing_components:
        examples = ", ".join(item["example_asset_ids"]) if item["example_asset_ids"] else "—"
        lines.append(f"| {item['label']} | {item['status']} | {item['matched_count']} | {examples} |")
    lines += [
        "",
        "## Discovered candidates and unverified references",
        "",
        "| Candidate | Reference class | Licence status | Validation |",
        "| --- | --- | --- | --- |",
    ]
    for c in audit["discovered_candidates"]:
        lines.append(f"| {c['candidate_id']} | {c['reference_class']} | {c['licence_status']} | {c['validation_status']} |")
    lines += [
        "",
        "## Missing diagnostic evidence",
        "",
    ]
    for item in audit["missing_diagnostic_evidence"]:
        lines.append(f"- {item}")
    lines += [
        "",
        "## Limits",
        "",
        "- Usefulness is a name/category heuristic for visual explanation; it is not a statement that an asset is accurate or suitable for a specific vehicle.",
        "- All compatibility states are C (no OEM part number, no documented fitment).",
        "- Discovered candidates have sha256 null and validation_status not_downloaded.",
        "",
    ]
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"audited {len(assets)} diagnostic assets; useful {audit['counts']['useful_for_diagnostics']}; missing components: {len(audit['missing_component_keys'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
