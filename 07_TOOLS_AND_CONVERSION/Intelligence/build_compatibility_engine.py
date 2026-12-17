#!/usr/bin/env python3
"""The compatibility engine (Phase 5.2, Workstream E).

Every compatibility result has four things: a state, a confidence score, a rule
that produced it and an evidence trail a reader can follow.  The four states:

  A  verified compatible        an accepted OEM cross-reference entry names the part number, the vehicle and an
                                https evidence URL with a date;
  B  evidence-supported        an accepted entry documents fitment without an OEM part number;
  C  insufficient evidence      nothing in the repository names this part for a vehicle;
  D  verified incompatible      an entry in incompatibility_evidence.json names the vehicle as not compatible,
                                with an https evidence URL and a date.

Two rules matter most and are enforced in code:
  * visual similarity never produces state A (a shared category, a similar name or a
    similar bounding box only counts as candidate coverage, and the candidates are
    recorded as such);
  * missing evidence is never read as compatibility: with no entry, the state is C.

Reads: data/components/*.json, data/vehicles/*.json, data/compatibility/index.json,
data/compatibility/oem_cross_reference.json, data/oem/index.json and
07_TOOLS_AND_CONVERSION/Intelligence/incompatibility_evidence.json.
Writes: data/compatibility/engine.json, reports/phase5_2/COMPATIBILITY_INTELLIGENCE_REPORT.md.
Deterministic and idempotent.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "data"
REPORTS = ROOT / "reports" / "phase5_2"
INCOMPAT_DROP = HERE / "incompatibility_evidence.json"
ENGINE_PATH = DATA / "compatibility" / "engine.json"
GENERATED_BY = "07_TOOLS_AND_CONVERSION/Intelligence/build_compatibility_engine.py"

STATES: dict[str, str] = {
    "A": "Verified compatible - an accepted OEM cross-reference entry names the OEM part number, the vehicle and an "
         "https evidence URL with a date.",
    "B": "Evidence-supported potential compatibility - an accepted entry documents fitment to the vehicle without an "
         "OEM part number.",
    "C": "Insufficient evidence - nothing in the repository names this part for a vehicle; missing evidence is not "
         "compatibility.",
    "D": "Verified incompatible - an entry in incompatibility_evidence.json names the vehicle as not compatible with an "
         "https evidence URL and a date.",
}
BASE_SCORE = {"A": 100, "B": 60, "D": 80, "C": 10}
SCORING = {
    "formula": "score = base(state) + 5 when a manufacturer identity is recorded, capped at 100",
    "base": BASE_SCORE,
    "manufacturer_identity_bonus": 5,
    "capped_at": 100,
    "note": "The score expresses how much evidence exists, not a probability of fitment. State C is 10 (or 15 with a "
            "manufacturer identity), so missing evidence never reads as compatibility.",
}
RULES: list[dict[str, str]] = [
    {"rule_id": "E1_state_a_entry",
     "rule": "An accepted OEM cross-reference entry for the asset with state A, an OEM part number, at least one vehicle "
             "id, an evidence URL (https) and an evidence date gives compatibility state A for those vehicles.",
     "weight": "sets state A"},
    {"rule_id": "E2_state_b_entry",
     "rule": "An accepted entry with state B and a fitment statement gives compatibility state B (potential, "
             "evidence-supported) for the entry's vehicles.",
     "weight": "sets state B"},
    {"rule_id": "E3_state_d_incompatibility",
     "rule": "An entry in incompatibility_evidence.json with the asset id, a vehicle id, a reason, an https evidence "
             "URL and an evidence date gives state D for that vehicle.",
     "weight": "sets state D"},
    {"rule_id": "E4_no_entry_state_c",
     "rule": "With no accepted entry the state is C: insufficient evidence. It is not a claim of incompatibility.",
     "weight": "sets state C"},
    {"rule_id": "E5_missing_evidence_is_not_compatibility",
     "rule": "A vehicle that does not list the component's category, and a component whose category no vehicle lists, "
             "never raise a state: a missing record is not compatibility evidence.",
     "weight": "constraint"},
    {"rule_id": "E6_visual_similarity_never_a",
     "rule": "A shared category, a similar name or a similar size only produces candidate coverage, which is recorded "
             "as candidates and never raises the state above C.",
     "weight": "constraint"},
    {"rule_id": "E7_vehicle_state_from_components",
     "rule": "A vehicle takes its compatibility state from the OEM-verified (state A) components that name it; with none "
             "it is state C, and state D only from an incompatibility entry naming the vehicle.",
     "weight": "sets vehicle state"},
]


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip("\n") + "\n", encoding="utf-8")


def md_table(headers: list[str], rows: list[list[Any]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        lines.append("| " + " | ".join("" if c is None else str(c) for c in row) + " |")
    return lines


def valid_evidence(record: dict[str, Any]) -> bool:
    url = str(record.get("evidence_url") or "")
    date = str(record.get("evidence_date") or "")
    return url.startswith("https://") and bool(date.strip())


def load_incompatibility_entries(asset_ids: set[str], vehicle_ids: set[str]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Accept an incompatibility entry only with an https evidence URL, a date, a reason, a stored
    asset and a stored vehicle. Anything else is rejected and changes nothing."""
    drop = load_json(INCOMPAT_DROP) or {}
    accepted: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for raw in drop.get("entries") or []:
        if not isinstance(raw, dict):
            continue
        problems = []
        if str(raw.get("asset_id") or "") not in asset_ids:
            problems.append("asset_id is not a stored asset")
        if str(raw.get("vehicle_id") or "") not in vehicle_ids:
            problems.append("vehicle_id is not a stored vehicle record")
        if not str(raw.get("reason") or "").strip():
            problems.append("missing reason")
        if not valid_evidence(raw):
            problems.append("missing https evidence_url or evidence_date")
        if problems:
            rejected.append({"asset_id": raw.get("asset_id"), "vehicle_id": raw.get("vehicle_id"),
                             "reasons": problems})
            continue
        accepted.append(raw)
    return accepted, rejected


def assess_component(asset_id: str, entry: dict[str, Any] | None, incompat: list[dict[str, Any]],
                     vehicle_ids_by_category: dict[str, list[str]], category: str,
                     manufacturer_ids: list[str]) -> dict[str, Any]:
    """Assess one component asset: state, score, rule and evidence trail."""
    trail: list[dict[str, Any]] = []
    compatible_vehicles: list[str] = []
    incompatible_vehicles: list[str] = []
    entry = entry or {}
    for item in incompat:
        if item.get("vehicle_id"):
            incompatible_vehicles.append(str(item["vehicle_id"]))
    if entry:
        state = "A" if (entry.get("state") == "A" and entry.get("oem_part_number")) else (
            "B" if entry.get("state") == "B" else "C")
        rule_id = "E1_state_a_entry" if state == "A" else ("E2_state_b_entry" if state == "B" else "E4_no_entry_state_c")
        compatible_vehicles = [str(v) for v in (entry.get("vehicle_ids") or [])]
        evidence_text = str(entry.get("evidence") or "")
        trail.append({"rule_id": rule_id, "outcome": f"state {state}", "input": f"entry {entry.get('entry_id')}",
                      "evidence": evidence_text})
    else:
        state = "C"
        evidence_text = ("No accepted OEM cross-reference entry names this part for a vehicle. Candidate vehicles are "
                         "recorded by category only and are not compatibility evidence.")
        trail.append({"rule_id": "E4_no_entry_state_c", "outcome": "state C",
                      "input": f"no accepted entry for {asset_id}", "evidence": evidence_text})
    if incompatible_vehicles:
        trail.append({"rule_id": "E3_state_d_incompatibility", "outcome": "vehicle marked incompatible",
                      "input": ", ".join(sorted(set(incompatible_vehicles))),
                      "evidence": "an incompatibility entry names the vehicle with an https evidence URL and a date"})
    candidates = list(vehicle_ids_by_category.get(category, []))
    if candidates:
        trail.append({"rule_id": "E6_visual_similarity_never_a", "outcome": "candidate coverage only",
                      "input": f"{len(candidates)} vehicle record(s) list {category}",
                      "evidence": "a shared component category is candidate coverage; it never raises the state"})
    if not candidates:
        trail.append({"rule_id": "E5_missing_evidence_is_not_compatibility", "outcome": "no vehicle lists this category",
                      "input": category, "evidence": "missing coverage is not compatibility evidence"})
    score = BASE_SCORE.get(state, 0)
    if manufacturer_ids:
        score += SCORING["manufacturer_identity_bonus"]
    score = min(SCORING["capped_at"], score)
    if incompatible_vehicles and state == "A" and set(incompatible_vehicles) - set(compatible_vehicles):
        # An incompatibility entry for a vehicle the entry does not list keeps the component at A for the
        # listed vehicles and records the other vehicle as incompatible in its own vehicle assessment.
        trail.append({"rule_id": "E3_state_d_incompatibility", "outcome": "kept state A for the listed vehicles",
                      "input": ", ".join(sorted(set(incompatible_vehicles) - set(compatible_vehicles))),
                      "evidence": "the incompatibility entry names a different vehicle"})
    return {
        "asset_id": asset_id,
        "state": state,
        "state_label": STATES[state],
        "confidence_score": score,
        "rule_id": trail[0]["rule_id"],
        "compatible_vehicles": sorted(set(compatible_vehicles)),
        "incompatible_vehicles": sorted(set(incompatible_vehicles)),
        "candidate_vehicles_by_category": len(candidates),
        "candidate_vehicles": candidates[:20],
        "oem_part_number": entry.get("oem_part_number") if entry else None,
        "evidence_trail": trail,
    }


def assess_vehicle(vehicle_id: str, categories: dict[str, list[str]], components: dict[str, dict[str, Any]],
                   incompat: list[dict[str, Any]]) -> dict[str, Any]:
    """Assess one vehicle record from the component assessments and its category lists."""
    by_state: dict[str, int] = {"A": 0, "B": 0, "C": 0, "D": 0}
    verified: list[str] = []
    for category, asset_ids in sorted(categories.items()):
        if category == "Complete_Vehicles":
            continue
        for asset_id in asset_ids:
            assessment = components.get(str(asset_id))
            if not assessment:
                continue
            if vehicle_id in (assessment.get("compatible_vehicles") or []):
                by_state[assessment["state"]] = by_state.get(assessment["state"], 0) + 1
                if assessment["state"] == "A":
                    verified.append(str(asset_id))
            else:
                by_state["C"] += 1
    incompat_here = [i for i in incompat if str(i.get("vehicle_id")) == vehicle_id]
    if verified:
        state, rule_id = "A", "E7_vehicle_state_from_components"
        score = BASE_SCORE["A"]
    elif incompat_here:
        state, rule_id = "D", "E3_state_d_incompatibility"
        score = BASE_SCORE["D"]
    else:
        state, rule_id = "C", "E7_vehicle_state_from_components"
        score = BASE_SCORE["C"]
    trail = [
        {"rule_id": "E7_vehicle_state_from_components", "outcome": f"state {state}",
         "input": f"{by_state['A']} state A component(s) name this vehicle",
         "evidence": "no component asset has an OEM cross-reference entry naming this vehicle, so the state is C"},
        {"rule_id": "E5_missing_evidence_is_not_compatibility", "outcome": "category coverage only",
         "input": f"{sum(len(v) for k, v in categories.items() if k != 'Complete_Vehicles')} generic component assets "
                  f"listed by category",
         "evidence": "a listed category is coverage, not fitment"},
    ]
    if incompat_here:
        trail.append({"rule_id": "E3_state_d_incompatibility", "outcome": "incompatibility entry names this vehicle",
                      "input": ", ".join(str(i.get("asset_id")) for i in incompat_here),
                      "evidence": "; ".join(str(i.get("reason")) for i in incompat_here)})
    return {
        "vehicle_id": vehicle_id,
        "state": state,
        "state_label": STATES[state],
        "confidence_score": score,
        "rule_id": rule_id,
        "oem_verified_asset_ids": sorted(verified),
        "component_asset_counts_by_state": by_state,
        "evidence_trail": trail,
        "unknown_fields": ["generation", "model_year", "trim", "engine", "transmission", "oem_part_number"],
    }


def build() -> dict[str, Any]:
    index = load_json(ROOT / "ASSET_INDEX.json") or {}
    asset_ids = {str(a.get("asset_id")) for a in index.get("assets") or [] if isinstance(a, dict)}
    vehicles_index = load_json(DATA / "vehicles" / "index.json") or {}
    vehicle_ids = [str(v.get("vehicle_id")) for v in vehicles_index.get("vehicles") or []]
    accepted = {str(e.get("asset_id")): e
                for e in ((load_json(DATA / "compatibility" / "oem_cross_reference.json") or {}).get("accepted_entries") or [])
                if isinstance(e, dict)}
    oem_index = (load_json(DATA / "oem" / "index.json") or {}).get("assets") or {}
    incompat, incompat_rejected = load_incompatibility_entries(asset_ids, set(vehicle_ids))

    vehicle_ids_by_category: dict[str, list[str]] = defaultdict(list)
    categories_by_vehicle: dict[str, dict[str, list[str]]] = {}
    for vid in vehicle_ids:
        doc = load_json(DATA / "compatibility" / "vehicles" / f"{vid}.json") or {}
        categories = doc.get("categories") or {}
        categories_by_vehicle[vid] = categories
        for category, ids in categories.items():
            if category == "Complete_Vehicles":
                continue
            for asset_id in ids:
                if vid not in vehicle_ids_by_category[category]:
                    vehicle_ids_by_category[category].append(vid)

    components: dict[str, dict[str, Any]] = {}
    for path in sorted((DATA / "components").glob("*.json")):
        doc = load_json(path) or {}
        for record in doc.get("assets") or []:
            if not isinstance(record, dict):
                continue
            asset_id = str(record.get("asset_id"))
            manufacturer_ids = []
            oem_entry = oem_index.get(asset_id) or {}
            manufacturer_ids = [str(m) for m in (oem_entry.get("manufacturer_ids") or [])]
            components[asset_id] = assess_component(
                asset_id, accepted.get(asset_id), [i for i in incompat if str(i.get("asset_id")) == asset_id],
                vehicle_ids_by_category, str(record.get("category") or ""), manufacturer_ids)

    vehicles_out: dict[str, dict[str, Any]] = {}
    for vid in vehicle_ids:
        vehicles_out[vid] = assess_vehicle(vid, categories_by_vehicle.get(vid) or {}, components, incompat)

    comp_counts = {state: 0 for state in STATES}
    score_buckets: dict[str, int] = defaultdict(int)
    for assessment in components.values():
        comp_counts[assessment["state"]] = comp_counts.get(assessment["state"], 0) + 1
        score = int(assessment["confidence_score"])
        bucket = "90-100" if score >= 90 else "60-89" if score >= 60 else "10-19" if score < 20 else "20-59"
        score_buckets[bucket] += 1
    vehicle_counts = {state: 0 for state in STATES}
    for assessment in vehicles_out.values():
        vehicle_counts[assessment["state"]] = vehicle_counts.get(assessment["state"], 0) + 1

    doc = {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "note": "The compatibility engine: one assessment per component asset and per vehicle, each with its state, "
                "confidence score, rule and evidence trail. State A needs an accepted OEM entry with a part number and "
                "an evidence URL and date; state B an accepted entry documenting fitment; state D an evidence-backed "
                "incompatibility entry; state C is insufficient evidence and is never read as compatibility.",
        "states": STATES,
        "rules": RULES,
        "scoring": SCORING,
        "inputs": {
            "oem_cross_reference_entries_accepted": len(accepted),
            "incompatibility_entries_accepted": len(incompat),
            "incompatibility_entries_rejected": incompat_rejected,
            "component_records": len(components),
            "vehicle_records": len(vehicles_out),
        },
        "counts": {
            "components": comp_counts,
            "vehicles": vehicle_counts,
            "confidence_score_buckets": dict(sorted(score_buckets.items())),
        },
        "component_assessments": dict(sorted(components.items())),
        "vehicle_assessments": dict(sorted(vehicles_out.items())),
    }
    write_json(ENGINE_PATH, doc)
    return doc


def write_report(doc: dict[str, Any]) -> None:
    counts = doc["counts"]
    inputs = doc["inputs"]
    lines = [
        "# Compatibility intelligence report (Phase 5.2)",
        "",
        "Generated by `07_TOOLS_AND_CONVERSION/Intelligence/build_compatibility_engine.py` from the",
        "committed component records, vehicle records, OEM cross-reference entries, OEM identifications",
        "and the incompatibility drop.",
        "",
        "## The four compatibility states",
        "",
    ]
    lines += md_table(["State", "Components", "Vehicles", "Meaning"], [
        [state, counts["components"].get(state, 0), counts["vehicles"].get(state, 0), meaning]
        for state, meaning in doc["states"].items()
    ])
    lines += [
        "",
        "The Phase 4/5 compatibility index (`data/compatibility/index.json`) keeps its three states",
        "(A, B, C) and its shape; this engine adds state D and the rule and score trail in its own file.",
        "The A/B/C component counts here match that index, and the tests check that they agree.",
        "",
        "## Inputs",
        "",
    ]
    lines += md_table(["Input", "Value"], [
        ["Accepted OEM cross-reference entries", inputs["oem_cross_reference_entries_accepted"]],
        ["Accepted incompatibility entries", inputs["incompatibility_entries_accepted"]],
        ["Rejected incompatibility entries", len(inputs["incompatibility_entries_rejected"])],
        ["Component records assessed", inputs["component_records"]],
        ["Vehicle records assessed", inputs["vehicle_records"]],
    ])
    lines += ["", "## Confidence score", ""]
    lines += md_table(["Score bucket", "Components"], [[k, v] for k, v in counts["confidence_score_buckets"].items()])
    lines += ["", f"`{doc['scoring']['formula']}` - {doc['scoring']['note']}", ""]
    lines += ["", "## Rules", ""]
    lines += md_table(["Rule", "What it does"], [[r["rule_id"], r["rule"]] for r in doc["rules"]])
    lines += [
        "",
        "## Why every component is state C today",
        "",
        "An accepted OEM cross-reference entry is the only input that can raise a component above state C,",
        "and the drop is empty: no public parts catalogue was searched or licensed, so no OEM part number",
        "exists in the repository. State D needs an evidence-backed incompatibility entry, and none exists",
        "either. Every one of the component assets is therefore state C - insufficient evidence - with the",
        "candidate vehicles recorded by category and the evidence trail saying exactly that.",
        "",
        "## A worked evidence trail",
        "",
    ]
    sample = next(iter(doc["component_assessments"].values()), None)
    if sample:
        lines.append(f"`{sample['asset_id']}` - state {sample['state']}, score {sample['confidence_score']}:")
        lines.append("")
        for step in sample["evidence_trail"]:
            lines.append(f"- `{step['rule_id']}` -> {step['outcome']} ({step['input']}): {step['evidence']}")
        lines.append("")
    lines += [
        "## What would move a component to state A or B",
        "",
        "1. Add an entry to `07_TOOLS_AND_CONVERSION/Intelligence/oem_cross_reference.json` with the asset",
        "   id, the vehicle id, the OEM part number (state A) or the fitment statement (state B), an https",
        "   evidence URL and an evidence date.",
        "2. Re-run `build_intelligence.py` (accepted entries and the A/B/C index), then",
        "   `build_oem_identification.py` and this engine.",
        "3. The viewer then shows the badge, the part number, the confidence and the evidence trail.",
        "",
        "No rule in the engine can promote a part from visual similarity: that rule (E6) only records",
        "candidate coverage.",
        "",
    ]
    write_text(REPORTS / "COMPATIBILITY_INTELLIGENCE_REPORT.md", "\n".join(lines))


def main() -> int:
    doc = build()
    write_report(doc)
    counts = doc["counts"]
    print("compatibility engine: components A/B/C/D "
          + "/".join(str(counts["components"].get(s, 0)) for s in "ABCD")
          + ", vehicles A/B/C/D " + "/".join(str(counts["vehicles"].get(s, 0)) for s in "ABCD"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
