#!/usr/bin/env python3
"""Phase 2 compatibility evidence matrix for Iran-market vehicles.

Reads the Workstream D vehicle coverage dataset and adds explicitly labelled
ECU/protocol evidence leads found in Phase 2 web research. Every vehicle keeps
`compatibility_claimed: false`: no compatibility is claimed from a vehicle or
engine name alone. Each evidence item records its source, source confidence,
applicability confidence and limitations.

Writes:
  OBD_DIAGNOSTICS_PREP/data/phase2/compatibility_evidence_matrix.json
  OBD_DIAGNOSTICS_PREP/phase2/COMPATIBILITY_EVIDENCE_MATRIX.md
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "OBD_DIAGNOSTICS_PREP"
D_PATH = BASE / "data" / "workstream_d" / "iran_vehicle_coverage.json"
SOURCE_PATH = BASE / "data" / "source_manifest.json"
OUT_JSON = BASE / "data" / "phase2" / "compatibility_evidence_matrix.json"
OUT_MD = BASE / "phase2" / "COMPATIBILITY_EVIDENCE_MATRIX.md"

PRIORITY_ORDER = [
    "Samand", "Dena", "IKCO_Dena_Plus", "Tara", "Runna", "IKCO_Soren", "IKCO_Reera",
    "Pride", "Tiba", "Quick", "Shahin", "SAIPA_Saina", "SAIPA_Aria", "SAIPA_Atlas", "SAIPA_Sahand",
    "Peugeot_206", "Peugeot_Pars", "Peugeot_207", "Peugeot_405", "Peugeot_407",
    "Renault_Logan", "Renault_Sandero", "MVM_X22", "MVM_X33", "Chery_Tiggo", "JAC_S5",
    "KMC_J7", "Haima_S7", "BYD_Iran_Lineup", "Bahman_Motor_Lineup", "Fownix_Lineup",
    "Lamari_Lineup", "Suzuki_Grand_Vitara", "Nissan_Teana", "Kia_Cerato", "Kia_Forte",
    "IKCO_Arisun",
]


def ev(eid: str, kind: str, claim: str, ref: str, source_confidence: str,
       applicability_confidence: str, verification_status: str, limitations: str,
       scope: str = "") -> dict[str, Any]:
    return {
        "evidence_id": eid,
        "kind": kind,
        "claim": claim,
        "evidence_ref": ref,
        "scope": scope,
        "source_confidence": source_confidence,
        "applicability_confidence": applicability_confidence,
        "verification_status": verification_status,
        "limitations": limitations,
    }


EVIDENCE: dict[str, dict[str, list[dict[str, Any]]]] = {
    "Samand": {
        "ecu_evidence": [
            ev("ev-samand-ef7-calibration", "ecu_calibration_family",
               "Wikipedia IKCO EF engines lists ECM/calibration families under EF7 technical details: Bosch ME 7.4.9NG / FC34ME and Siemens SIM2K-48VR",
               "src-wikipedia-ikco-ef-engines", "medium", "low", "secondary_tertiary_not_field_verified",
               "The article carries a maintenance notice. These are calibration-family names, not ECU part numbers; they apply to the EF7 engine family in a Samand and are not confirmed for every year or trim.",
               "Samand with EF7 engine family"),
            ev("ev-samand-ef7-service-doc-title", "ecu_family",
               "Search result snippet names a Scribd document: '0101044-Fuel Injection System-Samand LX Petrol EF7 Bosch ME7.4.9'",
               "src-google-search-samand-ef7", "low", "low", "search_result_snippet_unverified",
               "The Scribd document was not opened; only its search result title is visible. Treat as a lead for a Samand LX petrol EF7 service document.",
               "Samand LX petrol EF7"),
            ev("ev-samand-cng-siemens-ci4", "ecu_family",
               "Search snippet: hobDrive changelog lists 'IKCO Samand CNG units Siemens CI4 (DTC only)'",
               "src-google-search-samand-kwp", "low", "low", "search_result_snippet_unverified",
               "Snippet only, source page not read. The snippet names CNG units and says DTC only; it is not a full OBD-II capability claim.",
               "Samand CNG units per snippet"),
        ],
        "protocol_evidence": [
            ev("ev-samand-ef7-kwp2000", "obd_protocol",
               "AI overview states the Bosch ME7.4.9 ECU in the IKCO Samand EF7 communicates via ISO 14230-4 (KWP2000) over K-Line",
               "src-google-search-samand-ef7", "low", "low", "search_engine_ai_overview_unverified",
               "AI overview is generated text, not a fetched primary document. Confirm with adapter protocol detection and Mode 01 PID 1C; no compatibility claim.",
               "Samand EF7 with Bosch ME7.4.9 per overview"),
            ev("ev-samand-non-siemens-iso", "obd_protocol",
               "Search snippet: trip-computer compatibility PDFs list Samand (except Siemens) 2006 1.8 under ISO 9141/ISO 14230 columns",
               "src-google-search-samand-kwp", "low", "low", "search_result_snippet_unverified",
               "The PDFs were not read; the table column context is not confirmed. Do not treat as a verified ECU or model-specific protocol.",
               "Samand (except Siemens) 2006 1.8 per snippet"),
        ],
        "model_equivalence_evidence": [],
    },
    "Dena": {
        "ecu_evidence": [
            ev("ev-dena-ef7-calibration", "ecu_calibration_family",
               "EF7 calibration-family names from the IKCO EF engines page; the same page lists EF7-NA as used on Dena",
               "src-wikipedia-ikco-ef-engines", "medium", "low", "secondary_tertiary_not_field_verified",
               "Calibration family is listed under EF7, not specifically for Dena; the page carries a maintenance notice. Not an ECU part number and not confirmed on a Dena vehicle.",
               "Dena with EF7 engine family"),
        ],
        "protocol_evidence": [],
        "model_equivalence_evidence": [],
    },
    "IKCO_Dena_Plus": {
        "ecu_evidence": [
            ev("ev-dena-plus-ef7-calibration", "ecu_calibration_family",
               "EF7 calibration-family names from the IKCO EF engines page; EF7-NA, EF7-TC and EF7P variants are listed for Dena Plus",
               "src-wikipedia-ikco-ef-engines", "medium", "low", "secondary_tertiary_not_field_verified",
               "Calibration names are listed under the EF7 family; applicability to a particular Dena Plus engine/software is not verified.",
               "Dena Plus with EF7 family"),
        ],
        "protocol_evidence": [],
        "model_equivalence_evidence": [],
    },
    "IKCO_Soren": {
        "ecu_evidence": [
            ev("ev-soren-ef7-calibration", "ecu_calibration_family",
               "EF7 calibration-family names from the IKCO EF engines page; EF7-NA and EF7-TC are listed for Soren ELX",
               "src-wikipedia-ikco-ef-engines", "medium", "low", "secondary_tertiary_not_field_verified",
               "Calibration names are listed under EF7; applicability to a particular Soren year/engine is not verified.",
               "Soren ELX with EF7 family"),
        ],
        "protocol_evidence": [],
        "model_equivalence_evidence": [],
    },
    "Tara": {
        "ecu_evidence": [
            ev("ev-tara-ef7p-calibration", "ecu_calibration_family",
               "EF7 calibration-family names from the IKCO EF engines page; EF7P-TC lists IKCO Tara as an application",
               "src-wikipedia-ikco-ef-engines", "medium", "low", "secondary_tertiary_not_field_verified",
               "The calibration names are described under EF7 technical details, not confirmed for the EF7P-TC application; article has a maintenance notice.",
               "Tara with EF7P-TC per EF page"),
        ],
        "protocol_evidence": [],
        "model_equivalence_evidence": [],
    },
    "Peugeot_206": {
        "ecu_evidence": [],
        "protocol_evidence": [
            ev("ev-p206-kwp", "obd_protocol",
               "PinoutGuide Peugeot 206 compatibility table lists 1999-2005 variants as KWP SLOW/KWP FAST/ISO 14230-4/ISO 9141-2",
               "src-pinoutguide-peugeot-obd", "medium", "low", "secondary_community_pinout_table_not_iran_specific",
               "The page itself says the list is not 100% complete (updated 2022-05-11; pinout status +1/-0 from 3 reports). The table is global Peugeot 206 data; Iran-built ECUs may differ and no engine/year is confirmed for Iran.",
               "Global Peugeot 206 table, engine/year rows"),
            ev("ev-p206-2008-can", "obd_protocol",
               "PinoutGuide Peugeot 206 table lists a 2008 1.4 HDi 70HP row as CAN 11bit (500kb)",
               "src-pinoutguide-peugeot-obd", "medium", "low", "secondary_community_pinout_table_not_iran_specific",
               "Global Peugeot 206 table only; not verified for an Iran-built Peugeot 206 or a specific ECU calibration.",
               "Global Peugeot 206 2008 1.4 HDi 70HP row"),
        ],
        "model_equivalence_evidence": [],
    },
    "Peugeot_207": {
        "ecu_evidence": [],
        "protocol_evidence": [
            ev("ev-p207-kwp", "obd_protocol",
               "PinoutGuide Peugeot 207 table lists some 2006-2010 diesel/petrol variants as KWP FAST (e.g. 2006 1.6 HDi 90/110HP; 2009/2010 1.4 variant) and others as ISO 14230-4",
               "src-pinoutguide-peugeot-obd", "medium", "low", "secondary_community_pinout_table_not_iran_specific",
               "Global Peugeot 207 table; list is not 100% complete and Iran-built 207i ECUs may differ. Not model-year-specific for Iran.",
               "Global Peugeot 207 table rows"),
            ev("ev-p207-can", "obd_protocol",
               "PinoutGuide Peugeot 207 table lists several 2007-2009 variants (e.g. 1.4 16v diesel, 1.6 16V VTi, 1.6 THP, RC Cup) as CAN 11bit (500kb)",
               "src-pinoutguide-peugeot-obd", "medium", "low", "secondary_community_pinout_table_not_iran_specific",
               "Global Peugeot 207 table only; not verified against an Iran-built 207i ECU calibration.",
               "Global Peugeot 207 table rows"),
        ],
        "model_equivalence_evidence": [],
    },
    "Peugeot_407": {
        "ecu_evidence": [],
        "protocol_evidence": [
            ev("ev-p407-kwp", "obd_protocol",
               "PinoutGuide Peugeot 407 table lists 2004-2007 1.8/2.0/2.2 petrol and diesel rows as KWP FAST and some 407 SW rows as ISO 14230-4/ISO 9141-2",
               "src-pinoutguide-peugeot-obd", "medium", "low", "secondary_community_pinout_table_not_iran_specific",
               "Global Peugeot 407 table only; the page says its list is not 100% complete. Iran CBU import may have its own ECU calibration; not verified.",
               "Global Peugeot 407 table rows"),
            ev("ev-p407-can", "obd_protocol",
               "PinoutGuide Peugeot 407 table lists a 2006 2.0 HDi 136HP row as CAN 11bit (500kb)",
               "src-pinoutguide-peugeot-obd", "medium", "low", "secondary_community_pinout_table_not_iran_specific",
               "Global Peugeot 407 table only; not verified for an Iran-market 407 or a particular ECU.",
               "Global Peugeot 407 table row"),
        ],
        "model_equivalence_evidence": [],
    },
    "Peugeot_Pars": {
        "ecu_evidence": [],
        "protocol_evidence": [
            ev("ev-pars-kline", "obd_protocol",
               "AI overview states most Peugeot Pars ECUs communicate over K-Line (ISO 14230-4/KWP2000) and some older/PSA-derived builds use ISO 9141-2 rather than CAN on pins 6/14",
               "src-google-search-pars-obd", "low", "low", "search_engine_ai_overview_unverified",
               "AI overview only; the overview itself says exact protocol depends on the ECU hardware fitted. Not confirmed by a primary source or adapter read.",
               "Peugeot Pars generic per AI overview"),
        ],
        "model_equivalence_evidence": [],
    },
    "MVM_X22": {
        "ecu_evidence": [
            ev("ev-mvm-x22-ecu-family", "ecu_family",
               "AI overview states most MVM X22 (also sold as Chery Tiggo 2 / Tiggo 3x) use a Bosch or UAES ECU with K-Line fallback on Pin 7 for some older modules",
               "src-google-search-mvm-x22", "low", "low", "search_engine_ai_overview_unverified",
               "AI overview only; ECU make and Chery model equivalence are not confirmed in a primary document. No ECU part number.",
               "MVM X22 generic per AI overview"),
        ],
        "protocol_evidence": [
            ev("ev-mvm-x22-can", "obd_protocol",
               "AI overview states MVM X22 uses ISO 15765-4 CAN, 11-bit ID, 500 kbaud (ELM327 protocol 6)",
               "src-google-search-mvm-x22", "low", "low", "search_engine_ai_overview_unverified",
               "AI overview only; not verified on an Iran-market MVM X22. Non-engine modules may need manufacturer-specific diagnostics.",
               "MVM X22 generic per AI overview"),
        ],
        "model_equivalence_evidence": [
            ev("ev-mvm-x22-chery-equivalence", "model_equivalence",
               "Search snippets state MVM X22 Pro is sold/assembled in Iran under the Chery brand as Chery Tiggo 2 Pro, and the AI overview calls X22 the Chery Tiggo 2 / 3x",
               "src-google-search-mvm-x22", "low", "low", "search_result_snippet_unverified",
               "Part/seller snippets and an AI overview, not a primary homologation document. Even if equivalent, ECU calibration may differ by market.",
               "MVM X22 / Chery Tiggo 2 family"),
        ],
    },
    "Pride": {
        "ecu_evidence": [
            ev("ev-pride-ecu-variants", "ecu_family",
               "AI overview states Pride ECU variants include Siemens, Valeo, Sagem or locally produced units and that OBD-II support varies",
               "src-google-search-pride", "low", "low", "search_engine_ai_overview_unverified",
               "AI overview only; no specific ECU part number or year and no confirmed protocol. The referenced Arduino forum thread was not read.",
               "SAIPA/Kia Pride generic per AI overview"),
        ],
        "protocol_evidence": [],
        "model_equivalence_evidence": [],
    },
}


def main() -> int:
    d = json.loads(D_PATH.read_text(encoding="utf-8"))
    sources = json.loads(SOURCE_PATH.read_text(encoding="utf-8"))
    source_ids = {s.get("source_id") for s in sources.get("sources", [])}
    vehicles_by_id = {v.get("vehicle_id"): v for v in d.get("vehicles", [])}
    ordered = [vid for vid in PRIORITY_ORDER if vid in vehicles_by_id] + [vid for vid in vehicles_by_id if vid not in PRIORITY_ORDER]

    matrix_vehicles = []
    for idx, vid in enumerate(ordered, start=1):
        v = vehicles_by_id[vid]
        extra = EVIDENCE.get(vid, {"ecu_evidence": [], "protocol_evidence": [], "model_equivalence_evidence": []})
        for item in extra["ecu_evidence"] + extra["protocol_evidence"] + extra["model_equivalence_evidence"]:
            if item["evidence_ref"] not in source_ids:
                raise SystemExit(f"evidence_ref missing from source manifest: {item['evidence_ref']}")
        all_ev = extra["ecu_evidence"] + extra["protocol_evidence"] + extra["model_equivalence_evidence"]
        conf_rank = {"high": 3, "medium": 2, "low": 1, "none": 0}
        overall = "none"
        if all_ev:
            best = max(conf_rank.get(e["applicability_confidence"], 0) for e in all_ev)
            overall = {3: "high", 2: "medium", 1: "low", 0: "none"}[best]
        gaps = []
        if not extra["ecu_evidence"]:
            gaps.append("no ECU family or calibration evidence found in reviewed sources")
        if not extra["protocol_evidence"]:
            gaps.append("no OBD protocol evidence found in reviewed sources")
        if vid in EVIDENCE and any(e["applicability_confidence"] == "low" for e in all_ev):
            gaps.append("all evidence is low applicability (not verified for this exact vehicle/ECU)")
        matrix_vehicles.append({
            "vehicle_id": vid,
            "priority_rank": idx,
            "make": v.get("make"),
            "manufacturer": v.get("manufacturer"),
            "manufacturer_group": v.get("manufacturer_group"),
            "model": v.get("model"),
            "engine_variants": [e.get("name") for e in (v.get("engines") or [])],
            "engine_variants_evidence_refs": sorted({e.get("evidence_ref") for e in (v.get("engines") or []) if e.get("evidence_ref")}),
            "ecu_evidence": extra["ecu_evidence"],
            "protocol_evidence": extra["protocol_evidence"],
            "model_equivalence_evidence": extra["model_equivalence_evidence"],
            "compatibility_claimed": False,
            "overall_evidence_confidence": overall,
            "evidence_count": len(all_ev),
            "gaps": gaps,
            "existing_record": v.get("existing_record"),
        })

    out = {
        "schema_version": "1.0",
        "workstream": "obd-ai-diagnostics-preparation",
        "phase": "phase2_compatibility_evidence",
        "generated_by": "OBD_DIAGNOSTICS_PREP/tools/phase2_build_compatibility_matrix.py",
        "generated_on": date.today().isoformat(),
        "evidence_date": "2026-12-18",
        "title": "Iran Vehicle Compatibility Evidence Matrix — Phase 2",
        "rule": "No compatibility is claimed from a vehicle or engine name alone. Every entry has compatibility_claimed=false. Evidence gaps are kept explicit.",
        "confidence_levels": {
            "high": "Primary manufacturer/regulator document or a vehicle read; not achieved in this phase.",
            "medium": "Specific model/engine table or an encyclopedic source naming the system; still not field-verified for an Iran-market ECU.",
            "low": "Search overview/snippet, seller/parts listing or general statement; a lead needing confirmation.",
            "none": "No ECU or protocol evidence found in reviewed sources.",
        },
        "source_confidence_note": "source_confidence scores the source itself; applicability_confidence scores whether it applies to this exact Iranian vehicle/ECU. Both are recorded per evidence item.",
        "priority_note": "Priority order is a research ordering from the existing Iran-market vehicle records, not a sales ranking.",
        "counts": {
            "vehicles": len(matrix_vehicles),
            "vehicles_with_ecu_evidence": sum(1 for v in matrix_vehicles if v["ecu_evidence"]),
            "vehicles_with_protocol_evidence": sum(1 for v in matrix_vehicles if v["protocol_evidence"]),
            "vehicles_with_model_equivalence_evidence": sum(1 for v in matrix_vehicles if v["model_equivalence_evidence"]),
            "vehicles_with_any_evidence": sum(1 for v in matrix_vehicles if v["evidence_count"]),
            "vehicles_with_low_confidence_only": sum(1 for v in matrix_vehicles if v["evidence_count"] and v["overall_evidence_confidence"] == "low"),
            "compatibility_claims": 0,
        },
        "vehicles": matrix_vehicles,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# Iran Vehicle Compatibility Evidence Matrix — Phase 2",
        "",
        f"Generated: {out['generated_on']}. Evidence date: 2026-12-18.",
        "",
        "No compatibility is claimed from a vehicle or engine name alone. Every row has `compatibility_claimed: false`; ECU and protocol entries are evidence leads with explicit source confidence and applicability confidence.",
        "",
        "## Confidence levels",
        "",
        "| Level | Meaning |",
        "| --- | --- |",
        "| high | Primary manufacturer/regulator document or vehicle read (not achieved in this phase). |",
        "| medium | Specific model/engine table or encyclopedic source naming the system; not field-verified for an Iran-market ECU. |",
        "| low | Search overview/snippet, seller/parts listing or general statement; a lead needing confirmation. |",
        "| none | No ECU or protocol evidence found in reviewed sources. |",
        "",
        "## Summary",
        "",
        f"Vehicles in matrix: **{out['counts']['vehicles']}**. With ECU evidence: **{out['counts']['vehicles_with_ecu_evidence']}**. With protocol evidence: **{out['counts']['vehicles_with_protocol_evidence']}**. With any evidence: **{out['counts']['vehicles_with_any_evidence']}**. Claims of compatibility: **0**.",
        "",
        "## Priority vehicles",
        "",
        "| Rank | Vehicle | Engine variants (Workstream D evidence) | ECU evidence | Protocol evidence | Confidence | Gaps |",
        "| ---: | --- | --- | --- | --- | --- | --- |",
    ]
    for v in matrix_vehicles:
        if v["evidence_count"] == 0 and v["priority_rank"] > 15:
            continue
        engines = "; ".join(v["engine_variants"]) if v["engine_variants"] else "—"
        ecu = "; ".join(e["evidence_id"] for e in v["ecu_evidence"]) if v["ecu_evidence"] else "none"
        proto = "; ".join(e["evidence_id"] for e in v["protocol_evidence"]) if v["protocol_evidence"] else "none"
        gaps = "; ".join(v["gaps"]) if v["gaps"] else "—"
        lines.append(f"| {v['priority_rank']} | {v['vehicle_id']} | {engines} | {ecu} | {proto} | {v['overall_evidence_confidence']} | {gaps} |")
    lines += [
        "",
        "## Evidence details",
        "",
    ]
    for v in matrix_vehicles:
        if v["evidence_count"] == 0:
            continue
        lines += [f"### {v['vehicle_id']} ({v['make']} {v['model']})", ""]
        for e in v["ecu_evidence"] + v["protocol_evidence"] + v["model_equivalence_evidence"]:
            lines += [
                f"- **{e['evidence_id']}** ({e['kind']}) — {e['claim']}",
                f"  - source: `{e['evidence_ref']}`; source confidence: {e['source_confidence']}; applicability confidence: {e['applicability_confidence']}; status: {e['verification_status']}",
                f"  - scope: {e['scope'] or '—'}",
                f"  - limitations: {e['limitations']}",
            ]
        lines.append("")
    lines += [
        "## Vehicles without ECU/protocol evidence",
        "",
        "| Vehicle | Group | Engine variants in Workstream D | Missing evidence |",
        "| --- | --- | --- | --- |",
    ]
    for v in matrix_vehicles:
        if v["evidence_count"] == 0:
            engines = "; ".join(v["engine_variants"]) if v["engine_variants"] else "—"
            lines.append(f"| {v['vehicle_id']} | {v['manufacturer_group']} | {engines} | {'; '.join(v['gaps'])} |")
    lines += [
        "",
        "## Limits",
        "",
        "- All ECU/protocol evidence in this phase is low or medium applicability; none is a vehicle read or OEM service document.",
        "- Peugeot 206/207/407 protocol rows come from a global Peugeot community table; they are not Iran-built ECU calibration evidence.",
        "- Samand EF7 protocol evidence is an AI-overview lead; the Scribd/PDF leads were not opened.",
        "- MVM X22 protocol/ECU evidence is an AI-overview lead; the Chery Tiggo 2/3x equivalence is a lead, not a homologation fact.",
        "- Adapter runtime detection and Mode 09 (VIN/CALID/CVN/ECU name) plus Mode 01 PID 1C remain required before any vehicle is shown as protocol-confirmed.",
        "",
    ]
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"built matrix for {len(matrix_vehicles)} vehicles; evidence vehicles {out['counts']['vehicles_with_any_evidence']}; compatibility claims 0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
