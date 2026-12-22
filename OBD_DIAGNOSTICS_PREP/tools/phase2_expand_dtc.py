#!/usr/bin/env python3
"""Phase 2 DTC expansion, relationships and coverage report.

Reads the 36-record base knowledge base and the OBDex reviewed generic database
(`generic.min.json`, CC0) from a local cache path given by --obdex. Writes:
  OBD_DIAGNOSTICS_PREP/data/workstream_b/dtc_knowledge_base_phase2.json
  OBD_DIAGNOSTICS_PREP/data/phase2/dtc_relationships.json
  OBD_DIAGNOSTICS_PREP/data/phase2/dtc_coverage_report.json
  OBD_DIAGNOSTICS_PREP/phase2/DTC_COVERAGE_REPORT.md

Every added record keeps confirmed_fault=null and every cause confirmed=false.
OBDex common causes are recorded with their own likelihood; they are still only
possible causes for a specific vehicle. No OEM-specific claim is created.
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "OBD_DIAGNOSTICS_PREP"
BASE_KB = BASE / "data" / "workstream_b" / "dtc_knowledge_base.json"
OUT_KB = BASE / "data" / "workstream_b" / "dtc_knowledge_base_phase2.json"
OUT_REL = BASE / "data" / "phase2" / "dtc_relationships.json"
OUT_COV = BASE / "data" / "phase2" / "dtc_coverage_report.json"
OUT_MD = BASE / "phase2" / "DTC_COVERAGE_REPORT.md"

SEED_P_CODES = """
P0010 P0012 P0014 P0017 P0018 P0020 P0021 P0022
P0030 P0031 P0032 P0036 P0037 P0038 P0050 P0051 P0052 P0053 P0054 P0056 P0057 P0058
P0068 P0087 P0088 P0090 P0096 P0097 P0098
P0100 P0104 P0106 P0107 P0108 P0110 P0111 P0112 P0115 P0116 P0118 P0119
P0120 P0121 P0122 P0123 P0125
P0131 P0132 P0133 P0134 P0136 P0137 P0138 P0139 P0140 P0143 P0144 P0145 P0146 P0147
P0150 P0151 P0152 P0153 P0154 P0155 P0156 P0157 P0158 P0159 P0160 P0162 P0163 P0164 P0165 P0166 P0167
P0174 P0175 P0180 P0181 P0182 P0183 P0184 P0185 P0186 P0187 P0188 P0189 P0190 P0191 P0192 P0193
P0200 P0202 P0203 P0204 P0205 P0206 P0207 P0208
P0217 P0218 P0219 P0220 P0221 P0222 P0223 P0224 P0225 P0226 P0227 P0228 P0229
P0230 P0231 P0232 P0233 P0234 P0235 P0236 P0237 P0238 P0239 P0240
P0243 P0244 P0245 P0246 P0247 P0250 P0299 P0303 P0304 P0305 P0306 P0307 P0308
P0315 P0316 P0320 P0321 P0322 P0324 P0326 P0327 P0328 P0330 P0331 P0332 P0333 P0334 P0336
P0341 P0342 P0343 P0344 P0345 P0346 P0347 P0348 P0349
P0350 P0351 P0352 P0353 P0354 P0355 P0356 P0357 P0358 P0359
P0365 P0368 P0369 P0380 P0381 P0382 P0383 P0384 P0385 P0386 P0387 P0388 P0389
P0390 P0391 P0392 P0393 P0394
P0402 P0403 P0404 P0405 P0406 P0407 P0408 P0411 P0412 P0413 P0414 P0415 P0416 P0417 P0418 P0419
P0421 P0422 P0431 P0432 P0440 P0443 P0444 P0445 P0446 P0447 P0448 P0449
P0451 P0452 P0453 P0454 P0456 P0457 P0458 P0459 P0460 P0461 P0462 P0463
P0470 P0471 P0472 P0473 P0474 P0475 P0476 P0477 P0478 P0479
P0480 P0481 P0482 P0483 P0485 P0486 P0487 P0488 P0489 P0490 P0491 P0492 P0496 P0497 P0498 P0499
P0501 P0502 P0503 P0505 P0506 P0507 P0508 P0509 P0510 P0511 P0512 P0513 P0521 P0522 P0523 P0532 P0533 P0562 P0563 P0571
P0600 P0602 P0603 P0604 P0605 P0606 P0607 P0615 P0620 P0621 P0622 P0625 P0626 P0630 P0641 P0642 P0643 P0650 P0651 P0652 P0653 P0685 P0686 P0687 P0688
P0705 P0706 P0710 P0711 P0712 P0713 P0716 P0717 P0718 P0720 P0721 P0722 P0725 P0726 P0730 P0731 P0732 P0733 P0734 P0735 P0736
P0741 P0742 P0743 P0744 P0745 P0746 P0747 P0748 P0749 P0751 P0752 P0753 P0754 P0755 P0756 P0757 P0758 P0759 P0760 P0765 P0766 P0767 P0768 P0770 P0775 P0776 P0777 P0778 P0780 P0785 P0790 P0810 P0811 P0840 P0841 P0842 P0845
"""

PID_LABELS = {
    "05": "Engine coolant temperature",
    "06": "Short-term fuel trim bank 1",
    "07": "Long-term fuel trim bank 1",
    "0A": "Fuel pressure",
    "0B": "Intake manifold absolute pressure",
    "0C": "Engine speed",
    "0D": "Vehicle speed",
    "0E": "Timing advance",
    "0F": "Intake air temperature",
    "10": "Mass air flow",
    "11": "Throttle position",
    "14": "Oxygen sensor 1 voltage/trim",
    "15": "Oxygen sensor 2 voltage/trim",
    "24": "Oxygen sensor 1 lambda/voltage",
    "25": "Oxygen sensor 2 lambda/voltage",
    "2C": "Commanded EGR",
    "2D": "EGR error",
    "2E": "Commanded evaporative purge",
    "2F": "Fuel tank level",
    "32": "EVAP vapor pressure",
    "3C": "Catalyst temperature bank 1 sensor 1",
    "3D": "Catalyst temperature bank 2 sensor 1",
    "3E": "Catalyst temperature bank 1 sensor 2",
    "3F": "Catalyst temperature bank 2 sensor 2",
    "42": "Control module voltage",
    "53": "Absolute EVAP pressure",
    "54": "EVAP vapor pressure",
    "59": "Fuel rail absolute pressure",
    "5C": "Engine oil temperature",
    "5E": "Engine fuel rate",
}

PROCEDURES = [
    {
        "procedure_id": "PROC-P-FUEL-AIR",
        "title": "Fuel and air metering baseline check",
        "system": "powertrain",
        "services": ["01", "02", "06"],
        "pids": ["05", "06", "07", "0A", "0B", "0C", "10", "11", "14", "24", "42"],
        "steps": [
            "Record freeze frame and current fuel trims at idle and at ~2500 rpm.",
            "Compare MAF/MAP/throttle with OEM expected values and check intake leaks.",
            "Check fuel pressure/flow, injector operation and O2 sensor response.",
        ],
        "tests": [
            {"test": "Record freeze frame and live MAF/MAP/throttle/fuel-trim data at idle and ~2500 rpm", "obd_services": ["01", "02"], "pids": ["10", "0B", "11", "06", "07", "0C", "05"], "expected": "Values respond to RPM and stay within OEM limits; record a consistent lean/rich pattern rather than a single value."},
            {"test": "Inspect affected air/fuel components and perform an intake smoke test", "obd_services": [], "pids": [], "expected": "No unmetered air leak or mechanical restriction; connector/component damage ruled out."},
        ],
        "evidence_refs": ["src-wikipedia-obd-pids", "src-obdex-generic-database"],
        "limitations": "Generic procedure; OEM service limits and component locations must be read from the vehicle service data.",
    },
    {
        "procedure_id": "PROC-P-IGNITION-MISFIRE",
        "title": "Ignition and misfire baseline check",
        "system": "powertrain",
        "services": ["01", "02", "06"],
        "pids": ["05", "06", "07", "0B", "0C", "0E", "10"],
        "steps": [
            "Record freeze frame and Mode 06 misfire counters per cylinder where supported.",
            "Inspect spark plugs/coils and compare cylinder balance/compression.",
            "Check fuel delivery and intake for a lean leak.",
        ],
        "tests": [
            {"test": "Record freeze frame and Mode 06 misfire counters per cylinder", "obd_services": ["01", "02", "06"], "pids": ["0C", "0E", "0B", "10", "05", "06", "07"], "expected": "Counters/misfire identify affected cylinders or confirm random distribution."},
            {"test": "Inspect plugs/coils and perform compression or relative compression test", "obd_services": [], "pids": [], "expected": "Plugs/coils within specification; cylinder compression balanced within OEM limits."},
        ],
        "evidence_refs": ["src-wikipedia-obd-pids", "src-obdex-generic-database"],
        "limitations": "Generic procedure; Mode 06 support and misfire counter availability depend on the ECU.",
    },
    {
        "procedure_id": "PROC-P-EMISSIONS",
        "title": "Emissions, EGR, catalyst and EVAP check",
        "system": "powertrain",
        "services": ["01", "02", "06"],
        "pids": ["05", "0C", "0E", "14", "15", "24", "25", "2C", "2D", "2E", "32", "3C", "3D", "3E", "3F", "53", "54", "59"],
        "steps": [
            "Read freeze frame and fuel trims; check for rich/lean/misfire causes first.",
            "Compare upstream/downstream O2 and Mode 06 catalyst/EGR/EVAP results.",
            "Inspect EGR passages, EVAP hoses/valves and exhaust for leaks.",
        ],
        "tests": [
            {"test": "Record EVAP/EGR/catalyst live data, freeze frame and Mode 06 results where supported", "obd_services": ["01", "02", "06"], "pids": ["2C", "2D", "2E", "32", "54", "14", "24", "15", "25", "3C", "3D", "3E", "3F", "06", "07"], "expected": "Commands and sensor responses agree within OEM thresholds; log unsupported items rather than zero."},
            {"test": "Inspect EGR passages, EVAP hoses/valves and exhaust leaks", "obd_services": [], "pids": [], "expected": "No carbon blockage, hose leak or exhaust leak; valve movement verified."},
        ],
        "evidence_refs": ["src-wikipedia-obd-pids", "src-obdex-generic-database"],
        "limitations": "Generic procedure; catalyst/EVAP monitor thresholds and smoke-test methods are OEM/model specific.",
    },
    {
        "procedure_id": "PROC-P-IDLE-SPEED",
        "title": "Vehicle speed and idle control check",
        "system": "powertrain",
        "services": ["01", "02"],
        "pids": ["05", "06", "07", "0B", "0C", "0D", "11", "42"],
        "steps": [
            "Read idle RPM, throttle, MAP, fuel trims and vehicle speed on a safe drive only when appropriate.",
            "Inspect throttle body, idle air control and vacuum hoses for leaks/carbon.",
            "Record speed reference and any ABS/transmission warning codes.",
        ],
        "tests": [
            {"test": "Read idle RPM/throttle/MAP/fuel trims and log vehicle speed against a known reference only on a safe drive", "obd_services": ["01"], "pids": ["0C", "11", "0B", "05", "06", "07", "0D"], "expected": "Idle/speed values track the vehicle within OEM limits; no value guessed if PID is unsupported."},
            {"test": "Inspect throttle body/idle valve/vacuum hoses and check speed-sensor wiring", "obd_services": [], "pids": [], "expected": "No carbon blockage, vacuum leak or sensor/harness damage."},
        ],
        "evidence_refs": ["src-wikipedia-obd-pids", "src-obdex-generic-database"],
        "limitations": "Do not read vehicle speed while driving unsafely; speed sensor data may require enhanced ABS diagnostics.",
    },
    {
        "procedure_id": "PROC-P-ECU-CONTROL",
        "title": "Control module power, ground and calibration check",
        "system": "powertrain",
        "services": ["01", "03", "07", "09"],
        "pids": ["05", "0C", "42"],
        "steps": [
            "Record control-module voltage at rest, key-on and during cranking.",
            "Record VIN, CALID and CVN before any clearing or reprogramming.",
            "Check ECM power, ground and connectors per OEM data.",
        ],
        "tests": [
            {"test": "Record control-module voltage, freeze frame, CALID and CVN before clearing", "obd_services": ["01", "02", "09"], "pids": ["42", "0C", "05"], "expected": "Voltage within OEM range; CALID/CVN recorded; freeze frame captured."},
            {"test": "Check ECM power/ground/connector and any software or voltage event", "obd_services": [], "pids": [], "expected": "No voltage drop or connector fault; software/calibration mismatch ruled out."},
        ],
        "evidence_refs": ["src-wikipedia-obd-pids", "src-obdex-generic-database"],
        "limitations": "Reprogramming and module replacement follow OEM procedures; clearing is not a repair.",
    },
    {
        "procedure_id": "PROC-P-GENERIC",
        "title": "Powertrain generic code baseline check",
        "system": "powertrain",
        "services": ["01", "02", "03", "07", "0A"],
        "pids": ["05", "06", "07", "0B", "0C", "42"],
        "steps": [
            "Record stored, pending and permanent code status and freeze frame.",
            "Read live engine data relevant to the code and compare with OEM service data.",
            "Inspect the named component/system per OEM procedure.",
        ],
        "tests": [
            {"test": "Record code status, freeze frame and relevant live PIDs before any clearing", "obd_services": ["01", "02"], "pids": ["05", "06", "07", "0B", "0C", "42"], "expected": "Conditions and code status recorded; unsupported modes marked not supported."},
            {"test": "Inspect the named system/component per OEM service data", "obd_services": [], "pids": [], "expected": "Measured values compared with the OEM service limit; result recorded."},
        ],
        "evidence_refs": ["src-wikipedia-obd-pids", "src-obdex-generic-database"],
        "limitations": "Generic baseline; use the exact OEM definition and service limit.",
    },
    {
        "procedure_id": "PROC-P-TRANSMISSION",
        "title": "Transmission code and live-data check",
        "system": "powertrain",
        "services": ["01", "03", "07", "0A"],
        "pids": ["05", "0C", "0D"],
        "steps": [
            "Read TCM-specific codes with an OEM/enhanced scanner; generic Mode 03 may show only P0700.",
            "Check transmission fluid level/condition and wiring/solenoids per OEM data.",
            "Record the TCM code and test result before clearing.",
        ],
        "tests": [
            {"test": "Read TCM-specific codes and live transmission data with an OEM/enhanced scan", "obd_services": ["03", "07", "0A"], "pids": ["05", "0C", "0D"], "expected": "TCM code identifies the subsystem; live data within OEM behavior."},
            {"test": "Check transmission fluid level/condition and loom/solenoid checks per OEM data", "obd_services": [], "pids": [], "expected": "Fluid correct; resistance/signal and harness within specification."},
        ],
        "evidence_refs": ["src-wikipedia-obd", "src-wikipedia-obd-pids", "src-obdex-generic-database"],
        "limitations": "Generic OBD-II often cannot read TCM codes or live transmission data; enhanced/OEM diagnostics required.",
    },
    {
        "procedure_id": "PROC-B-BODY-MODULES",
        "title": "Body module and restraint check",
        "system": "body",
        "services": ["03", "07", "09"],
        "pids": ["42", "0C"],
        "steps": [
            "Read all module codes with an OEM/enhanced scanner and record which module stored the code.",
            "Check module power/ground/connectors and safety precautions per OEM data.",
            "Record freeze frame/status before clearing; do not probe airbag circuits without battery disconnect and wait time.",
        ],
        "tests": [
            {"test": "Read all body modules with an OEM/enhanced scanner and record the storing module", "obd_services": ["03", "07"], "pids": [], "expected": "Module identified; code status recorded; generic access limitation noted."},
            {"test": "Check power/ground/connectors and follow OEM safety procedure for the affected module", "obd_services": [], "pids": ["42"], "expected": "Power/ground normal; no wiring/connector fault."},
        ],
        "evidence_refs": ["src-wikipedia-obd", "src-wikipedia-obd-pids", "src-obdex-generic-database"],
        "limitations": "Body codes usually require enhanced/OEM diagnostics; airbag circuits need OEM safety precautions.",
    },
    {
        "procedure_id": "PROC-C-CHASSIS-ABS",
        "title": "Chassis and ABS wheel-speed check",
        "system": "chassis",
        "services": ["03", "07"],
        "pids": ["42", "0D"],
        "steps": [
            "Read ABS/chassis module codes and live wheel-speed data with an OEM/enhanced scanner.",
            "Inspect wheel-speed sensor, tone ring, hub and harness.",
            "Check ABS/VDC fuses, power and grounds per OEM data.",
        ],
        "tests": [
            {"test": "Read ABS/chassis codes and wheel-speed live data with an OEM/enhanced scanner", "obd_services": ["03", "07"], "pids": ["0D", "42"], "expected": "Wheel speeds consistent across wheels; module code recorded."},
            {"test": "Inspect sensor/tone ring/hub/harness and ABS module power/ground", "obd_services": [], "pids": [], "expected": "No damage/debris; power and ground within specification."},
        ],
        "evidence_refs": ["src-wikipedia-obd", "src-wikipedia-obd-pids", "src-obdex-generic-database"],
        "limitations": "Chassis/ABS codes and wheel-speed data usually require enhanced/OEM diagnostics.",
    },
    {
        "procedure_id": "PROC-U-NETWORK-CAN",
        "title": "Network communication and CAN bus check",
        "system": "network",
        "services": ["01", "03", "07"],
        "pids": ["42", "0C"],
        "steps": [
            "Check battery voltage and whether the ECM/PCM answers a standard Mode 01 request.",
            "Read all module codes with an OEM-capable scan and map online/offline modules.",
            "Check CAN continuity/termination, module power/ground and connectors per OEM wiring data.",
        ],
        "tests": [
            {"test": "Read all module codes and record online/offline modules", "obd_services": ["03", "07"], "pids": ["42", "0C"], "expected": "Map of responding modules; additional U codes collected."},
            {"test": "Check CAN continuity/termination and module power/ground per OEM wiring data", "obd_services": [], "pids": [], "expected": "Bus and power/ground within specification."},
        ],
        "evidence_refs": ["src-wikipedia-obd", "src-wikipedia-obd-pids", "src-obdex-generic-database"],
        "limitations": "Network codes may require enhanced/OEM diagnostics and CAN access.",
    },
]

SYSTEM_TO_PROC = {
    "engine_air_fuel_metering": "PROC-P-FUEL-AIR",
    "engine_ignition_misfire": "PROC-P-IGNITION-MISFIRE",
    "engine_emissions": "PROC-P-EMISSIONS",
    "vehicle_speed_idle": "PROC-P-IDLE-SPEED",
    "engine_controls_ecu": "PROC-P-ECU-CONTROL",
    "transmission": "PROC-P-TRANSMISSION",
    "powertrain_generic": "PROC-P-GENERIC",
    "body": "PROC-B-BODY-MODULES",
    "chassis": "PROC-C-CHASSIS-ABS",
    "network": "PROC-U-NETWORK-CAN",
}
ASSET_EXAMPLES = [
    ("spark plug", ["G3D-SIMREADY-ENGINECOMPONENT-SPARK-PLUG-B01"]),
    ("fuel injector", ["G3D-SIMREADY-FUELSYSTEM-FUEL-INJECTOR-A01"]),
    ("engine control", ["G3D-SIMREADY-ELECTRICALSYSTEM-ENGINE-CONTROL-MODULE-A01", "G3D-KAYQUER-CARPARTS-ENGINE-CONTROL-UNIT-N1"]),
    ("ecu", ["G3D-SIMREADY-ELECTRICALSYSTEM-ENGINE-CONTROL-MODULE-A01", "G3D-KAYQUER-CARPARTS-ENGINE-CONTROL-UNIT-N1"]),
    ("battery", ["G3D-MINT-COMP-CAR-BATTERY"]),
    ("alternator", ["G3D-SIMREADY-ELECTRICALSYSTEM-ALTERNATOR-A01"]),
    ("thermostat", ["G3D-SIMREADY-COOLINGSYSTEM-THERMOSTAT-A01"]),
    ("brake booster", ["G3D-SIMREADY-BRAKESYSTEM-BRAKE-BOOSTER-A01"]),
    ("coilover", ["G3D-SIMREADY-SUSPENSION-COILOVER-FRONT-REMOTERESERVOIR-B01"]),
    ("air filter", ["G3D-KAYQUER-CARPARTS-AIR-FILTER-N1"]),
    ("clutch", ["G3D-KAYQUER-CARPARTS-CLUTCH-N1"]),
    ("intake manifold", ["G3D-SIMREADY-FUELSYSTEM-INTAKE-MANIFOLD-A01"]),
    ("fuel tank", ["G3D-SIMREADY-FUELSYSTEM-FUEL-TANK-C01"]),
    ("radiator", ["G3D-MINT-COMP-CAR-RADIATOR"]),
]


def subsystem_for(code: str) -> str:
    if code.startswith(("P00", "P01", "P02")):
        return "engine_air_fuel_metering"
    if code.startswith("P03"):
        return "engine_ignition_misfire"
    if code.startswith("P04"):
        return "engine_emissions"
    if code.startswith("P05"):
        return "vehicle_speed_idle"
    if code.startswith("P06"):
        return "engine_controls_ecu"
    if code.startswith(("P07", "P08")):
        return "transmission"
    if code.startswith("P2"):
        return "engine_emissions"
    if code.startswith("B"):
        return "body"
    if code.startswith("C"):
        return "chassis"
    if code.startswith("U"):
        return "network"
    return "powertrain_generic"


def system_for(code: str) -> str:
    return {"P": "powertrain", "B": "body", "C": "chassis", "U": "network"}.get(code[:1], "powertrain")


def category_for_component(name: str) -> str:
    low = (name or "").lower()
    if any(w in low for w in ["sensor"]):
        return "Sensors_And_Electronics"
    if any(w in low for w in ["battery", "alternator", "starter", "wiring", "fuse", "relay", "module", "ecu", "control"]):
        return "Electrical_Components"
    if any(w in low for w in ["spark", "ignition", "coil", "engine", "air_filter", "air filter", "camshaft", "crankshaft", "flywheel"]):
        return "Engine_Components"
    if any(w in low for w in ["injector", "fuel", "evap", "purge", "tank", "carburetor", "intake"]):
        return "Fuel_System"
    if any(w in low for w in ["coolant", "thermostat", "radiator", "fan", "cooling"]):
        return "Cooling_System"
    if any(w in low for w in ["brake", "caliper", "rotor", "wheel speed", "abs"]):
        return "Braking_Components"
    if any(w in low for w in ["transmission", "solenoid", "clutch", "differential", "gearbox", "driveshaft"]):
        return "Transmission_Components"
    if any(w in low for w in ["suspension", "shock", "spring", "control arm", "anti-roll", "strut"]):
        return "Suspension_Components"
    if any(w in low for w in ["airbag", "seat", "restraint", "belt"]):
        return "Interior_Components"
    return "Unmapped"


def example_assets_for(component: str) -> list[str]:
    low = (component or "").lower()
    for needle, ids in ASSET_EXAMPLES:
        if needle in low:
            return ids
    return []


def build_added_record(obdex_entry: dict[str, Any]) -> dict[str, Any]:
    code = obdex_entry["code"]
    subsystem = subsystem_for(code)
    procedure_id = SYSTEM_TO_PROC.get(subsystem, "PROC-P-GENERIC")
    procedure = next((p for p in PROCEDURES if p["procedure_id"] == procedure_id), PROCEDURES[0])
    title = (obdex_entry.get("title") or {}).get("en") or "Unknown generic title"
    desc_full = (obdex_entry.get("description") or {}).get("en") or ""
    symptoms = []
    for item in obdex_entry.get("symptoms") or []:
        if isinstance(item, dict) and item.get("en"):
            symptoms.append(item["en"])
    causes = []
    for item in obdex_entry.get("common_causes") or []:
        label = (item.get("label") or {}).get("en") if isinstance(item.get("label"), dict) else None
        if label:
            causes.append({
                "cause": label,
                "likelihood": "possible",
                "confirmed": False,
                "obdex_likelihood": item.get("likelihood") if item.get("likelihood") in ("high", "medium", "low") else None,
                "source": "OBDex",
            })
    components = []
    for cname in obdex_entry.get("affected_components") or []:
        components.append({
            "name": cname,
            "component_category": category_for_component(cname),
            "example_asset_ids": example_assets_for(cname),
        })
    sources = [s for s in (obdex_entry.get("sources") or []) if isinstance(s, str)]
    return {
        "code": code,
        "description": title,
        "category": code[:1],
        "system": system_for(code),
        "subsystem": subsystem,
        "related_components": components,
        "common_symptoms": symptoms,
        "possible_causes": causes,
        "recommended_diagnostic_tests": procedure["tests"],
        "sensor_pids": procedure["pids"],
        "procedure_ids": [procedure_id],
        "source_refs": ["src-obdex-generic-database", "src-wikipedia-obd-pids", "src-sae-j2012-secondary"],
        "evidence_quality": "reviewed_open_database_with_cited_sources",
        "verification_status": "generic_definition_reviewed_not_vehicle_verified",
        "confirmed_fault": None,
        "obdex": {
            "reviewed": obdex_entry.get("reviewed"),
            "references": obdex_entry.get("references") or [],
            "related_codes": obdex_entry.get("related_codes") or [],
            "flags": obdex_entry.get("flags") or {},
            "source_count": len(sources),
            "sources": sources[:3],
            "description_en": desc_full[:1600],
        },
        "notes": "Expanded Phase 2 generic entry from OBDex (reviewed community database with cited sources). Causes are possible causes only; no vehicle-specific confirmation.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--obdex", type=Path, required=True, help="path to OBDex generic.min.json")
    args = parser.parse_args()

    base = json.loads(BASE_KB.read_text(encoding="utf-8"))
    obdex = json.loads(args.obdex.read_text(encoding="utf-8"))
    obdex_by_code = {r.get("code"): r for r in obdex if isinstance(r, dict) and r.get("code")}
    reviewed_obdex = {c: r for c, r in obdex_by_code.items() if r.get("reviewed") and r.get("title")}

    base_records = list(base.get("records") or [])
    base_codes = {r.get("code") for r in base_records}
    seed = []
    for token in SEED_P_CODES.split():
        token = token.strip().upper()
        if token and token not in seed:
            seed.append(token)
    for prefix in ("B0", "C0", "U0"):
        extras = sorted(c for c, r in reviewed_obdex.items() if c.startswith(prefix) and c not in base_codes and c not in seed)
        seed.extend(extras[:20])

    # Phase 4 expansion: every reviewed OBDex generic-range P0xx code with a
    # stated cause (the KB schema requires at least one possible cause) is added.
    # Base and earlier curated records are preserved unchanged.
    p0_added_window = []
    p0_skipped_no_cause = []
    for code in sorted(reviewed_obdex):
        if not (len(code) == 5 and code.startswith("P0")):
            continue
        if code in base_codes or code in seed:
            continue
        entry = reviewed_obdex[code]
        causes_present = any(
            isinstance(item, dict)
            and isinstance(item.get("label"), dict)
            and bool((item.get("label") or {}).get("en"))
            for item in (entry.get("common_causes") or [])
        )
        if causes_present:
            p0_added_window.append(code)
        else:
            p0_skipped_no_cause.append(code)
    seed.extend(p0_added_window)

    added: list[dict[str, Any]] = []
    missing_seed: list[str] = []
    for code in seed:
        if code in base_codes or code in {r["code"] for r in added}:
            continue
        entry = reviewed_obdex.get(code)
        if not entry:
            missing_seed.append(code)
            continue
        added.append(build_added_record(entry))
    records = base_records + added
    all_codes = {r.get("code") for r in records}

    kb_out = {
        "schema_version": "1.0",
        "workstream": "obd-ai-diagnostics-preparation",
        "phase": "phase2_dtc_expansion",
        "generated_by": "OBD_DIAGNOSTICS_PREP/tools/phase2_expand_dtc.py",
        "generated_on": date.today().isoformat(),
        "evidence_date": "2026-12-18",
        "title": "Expanded generic DTC knowledge base (base 36 + OBDex-reviewed generic records)",
        "note": "Base records are preserved unchanged. Added records use reviewed OBDex generic entries with their cited sources and reviewed date. Every cause remains a possible cause (confirmed=false) and every confirmed_fault is null. P0xx generic-range codes from the reviewed OBDex dataset are included when they have a stated cause. Not vehicle-specific; exact OEM definitions can differ.",
        "confirmation_rule": base.get("confirmation_rule"),
        "source_ids": sorted(set(base.get("source_ids") or []) | {"src-obdex-generic-database"}),
        "scope": {
            "code_count": len(records),
            "base_records": len(base_records),
            "added_records": len(added),
            "seed_codes_missing_from_obdex": len(missing_seed),
            "obdex_total_codes": len(obdex_by_code),
            "obdex_reviewed_codes": len(reviewed_obdex),
            "p0_generic_codes_with_stated_cause_added_in_phase4": len(p0_added_window),
            "p0_generic_codes_without_stated_cause_skipped": len(p0_skipped_no_cause),
            "not_covered": "This expanded KB is a curated generic subset, not all 9,533 OBDex codes. Phase 4 adds the reviewed OBDex P0xx generic-range codes that have a stated cause, plus the earlier curated P list and first 20 OBDex reviewed codes per B0/C0/U0 prefix. No OEM-specific P1/P2/P3 codes are added beyond generic OBDex entries.",
        },
        "records": records,
    }
    OUT_KB.parent.mkdir(parents=True, exist_ok=True)
    OUT_KB.write_text(json.dumps(kb_out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Relationships and procedure links
    procedures_out = [{
        "procedure_id": p["procedure_id"],
        "title": p["title"],
        "system": p["system"],
        "services": p["services"],
        "pids": p["pids"],
        "steps": p["steps"],
        "tests": p["tests"],
        "evidence_refs": p["evidence_refs"],
        "limitations": p["limitations"],
    } for p in PROCEDURES]
    relationships = []
    for rec in records:
        code = rec["code"]
        pid_list = rec.get("sensor_pids") or []
        if not pid_list:
            procedure_id = rec.get("procedure_ids", [None])[0] if rec.get("procedure_ids") else None
            proc = next((p for p in PROCEDURES if p["procedure_id"] == procedure_id), PROCEDURES[0])
            pid_list = proc["pids"]
        proc_ids = rec.get("procedure_ids") or [SYSTEM_TO_PROC.get(rec.get("subsystem", ""), "PROC-P-GENERIC")]
        comps = rec.get("related_components") or []
        missing = []
        if not pid_list:
            missing.append("sensor_pids")
        if not comps:
            missing.append("related_components")
        if not any(c.get("example_asset_ids") for c in comps):
            missing.append("component_asset_examples")
        if not (rec.get("obdex", {}) or {}).get("related_codes"):
            missing.append("obdex_related_codes")
        relationships.append({
            "code": code,
            "system": rec.get("system"),
            "subsystem": rec.get("subsystem"),
            "procedure_ids": proc_ids,
            "sensor_pids": pid_list,
            "sensor_labels": [PID_LABELS.get(pid, f"PID {pid}") for pid in pid_list],
            "component_names": [c.get("name") for c in comps if c.get("name")],
            "component_categories": sorted({c.get("component_category") for c in comps if c.get("component_category") and c.get("component_category") != "Unmapped"}),
            "related_codes": (rec.get("obdex", {}) or {}).get("related_codes") or [],
            "symptoms_count": len(rec.get("common_symptoms") or []),
            "possible_cause_count": len(rec.get("possible_causes") or []),
            "missing_relationships": missing,
        })

    gap_counts = {
        "codes_without_sensor_pids": sum(1 for r in relationships if "sensor_pids" in r["missing_relationships"]),
        "codes_without_related_components": sum(1 for r in relationships if "related_components" in r["missing_relationships"]),
        "codes_without_component_asset_examples": sum(1 for r in relationships if "component_asset_examples" in r["missing_relationships"]),
        "codes_without_obdex_related_codes": sum(1 for r in relationships if "obdex_related_codes" in r["missing_relationships"]),
        "total_relationships": len(relationships),
    }
    rel_out = {
        "schema_version": "1.0",
        "workstream": "obd-ai-diagnostics-preparation",
        "phase": "phase2_dtc_relationships",
        "generated_by": "OBD_DIAGNOSTICS_PREP/tools/phase2_expand_dtc.py",
        "generated_on": date.today().isoformat(),
        "evidence_date": "2026-12-18",
        "note": "DTC-to-symptom, sensor/PID, component and procedure links. Links are generic associations, not a diagnosis; missing_relationships lists where the library has no asset or no OBDex related code.",
        "counts": gap_counts,
        "procedures": procedures_out,
        "relationships": relationships,
    }
    OUT_REL.parent.mkdir(parents=True, exist_ok=True)
    OUT_REL.write_text(json.dumps(rel_out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Coverage report against all reviewed OBDex codes
    obdex_reviewed_codes = sorted(reviewed_obdex)
    cat_totals: dict[str, int] = {}
    family_totals: dict[str, int] = {}
    family_category: dict[str, str] = {}
    for code in obdex_reviewed_codes:
        cat = code[:1]
        fam = code[:3]
        cat_totals[cat] = cat_totals.get(cat, 0) + 1
        family_totals[fam] = family_totals.get(fam, 0) + 1
        family_category[fam] = cat
    kb_cat: dict[str, int] = {}
    kb_family: dict[str, int] = {}
    for code in all_codes:
        cat = code[:1]
        fam = code[:3]
        kb_cat[cat] = kb_cat.get(cat, 0) + 1
        kb_family[fam] = kb_family.get(fam, 0) + 1
    categories = {}
    for cat in sorted(set(cat_totals) | set(kb_cat)):
        total = cat_totals.get(cat, 0)
        covered = kb_cat.get(cat, 0)
        categories[cat] = {
            "obdex_reviewed_codes": total,
            "kb_records": covered,
            "coverage_fraction": round(covered / total, 4) if total else None,
        }
    families = []
    for fam in sorted(family_totals, key=lambda f: (-family_totals[f], f)):
        families.append({
            "family": fam,
            "category": family_category.get(fam),
            "obdex_reviewed_codes": family_totals[fam],
            "kb_records": kb_family.get(fam, 0),
            "coverage_fraction": round(kb_family.get(fam, 0) / family_totals[fam], 4) if family_totals[fam] else None,
        })
    missing_top = [f for f in families if f["kb_records"] == 0][:40]

    cov_out = {
        "schema_version": "1.0",
        "workstream": "obd-ai-diagnostics-preparation",
        "phase": "phase2_dtc_coverage",
        "generated_by": "OBD_DIAGNOSTICS_PREP/tools/phase2_expand_dtc.py",
        "generated_on": date.today().isoformat(),
        "evidence_date": "2026-12-18",
        "obdex_database": {
            "url": "https://foerbsnavi.github.io/OBDex/generic.min.json",
            "licence": "CC0 per OBDex README",
            "total_codes": len(obdex_by_code),
            "reviewed_codes": len(reviewed_obdex),
            "reviewed_date_examples": sorted({str(r.get("reviewed")) for r in reviewed_obdex.values()})[:5],
        },
        "coverage": {
            "base_records": len(base_records),
            "expanded_records": len(records),
            "added_records": len(added),
            "by_category": categories,
            "families": families,
            "missing_families_with_zero_kb_coverage": missing_top,
            "missing_codes_seed_not_in_obdex": missing_seed,
            "relationship_gaps": gap_counts,
        },
        "notes": [
            "Coverage is measured against all reviewed OBDex generic codes; it is not a claim of OEM completeness.",
            "The expanded KB is a curated subset, not all 9,533 codes; Phase 4 adds the reviewed P0xx generic-range codes that state at least one possible cause.",
            "OBDex sources were not re-fetched; every record keeps its reviewed date and first three source URLs.",
            "Generic causes remain possible causes; no confirmed fault exists.",
        ],
    }
    OUT_COV.parent.mkdir(parents=True, exist_ok=True)
    OUT_COV.write_text(json.dumps(cov_out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# DTC Coverage Report — Phase 2",
        "",
        f"Generated: {cov_out['generated_on']}. Evidence date: 2026-12-18.",
        "",
        f"Base KB: **{len(base_records)}** records. Expanded Phase 4 KB: **{len(records)}** records ({len(added)} added). OBDex reviewed generic codes available: **{len(reviewed_obdex)}**.",
        "",
        "Phase 4 adds every reviewed OBDex P0xx generic-range code that states at least one possible cause; codes without a stated cause are skipped so the schema's possible-cause requirement is not filled with invented text. Every added entry keeps `confirmed_fault: null` and `confirmed: false` on every possible cause. OBDex sources were not re-fetched by this workstream.",
        "",
        "## Coverage by category against OBDex reviewed codes",
        "",
        "| Category | OBDex reviewed codes | KB records | Coverage |",
        "| --- | ---: | ---: | ---: |",
    ]
    for cat, item in categories.items():
        pct = "—" if item["coverage_fraction"] is None else f"{item['coverage_fraction'] * 100:.2f}%"
        lines.append(f"| {cat} | {item['obdex_reviewed_codes']} | {item['kb_records']} | {pct} |")
    lines += [
        "",
        "## Largest OBDex families (top 30 by reviewed-code count)",
        "",
        "| Family | Category | OBDex codes | KB records | Coverage |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for f in families[:30]:
        pct = "—" if f["coverage_fraction"] is None else f"{f['coverage_fraction'] * 100:.1f}%"
        lines.append(f"| {f['family']} | {f['category']} | {f['obdex_reviewed_codes']} | {f['kb_records']} | {pct} |")
    lines += [
        "",
        "## Families with zero KB coverage (top 40)",
        "",
        "| Family | Category | OBDex codes |",
        "| --- | --- | ---: |",
    ]
    for f in missing_top:
        lines.append(f"| {f['family']} | {f['category']} | {f['obdex_reviewed_codes']} |")
    lines += [
        "",
        "## Relationship gaps",
        "",
        "| Gap | Codes |",
        "| --- | ---: |",
        f"| Without sensor/PID mapping | {gap_counts['codes_without_sensor_pids']} |",
        f"| Without related components | {gap_counts['codes_without_related_components']} |",
        f"| Without a stored component asset example | {gap_counts['codes_without_component_asset_examples']} |",
        f"| Without OBDex related codes | {gap_counts['codes_without_obdex_related_codes']} |",
        "",
        "## Limits",
        "",
        "- OBDex is a reviewed community database, not the official SAE J2012 text.",
        "- No DTC is confirmed for any vehicle; generic causes are possible causes only.",
        "- A production KB needs OEM service-data licensing/review and test-limit validation.",
        "",
    ]
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"base {len(base_records)}, added {len(added)}, total {len(records)}; obdex reviewed {len(reviewed_obdex)}; seed missing {len(missing_seed)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
