#!/usr/bin/env python3
"""Validate the OBD diagnostics preparation datasets (standard library only).

Checks:
  * every JSON file parses;
  * Workstream A: acquired records carry a SHA-256 and a valid existing local_path;
    discovered candidates never count as acquired (sha256 null, discovered_only);
  * Workstream B: every cause is unconfirmed (confirmed == false) and every record has
    confirmed_fault == null; DTC codes are unique and 5 characters long;
  * Workstream C: exactly the seven requested screens exist with required fields;
  * Workstream D: no vehicle claims an ECU or protocol without an evidence ref.

It does not re-validate GLBs or re-download sources. Run it from anywhere:

    python3 OBD_DIAGNOSTICS_PREP/tools/validate_workstream.py
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "OBD_DIAGNOSTICS_PREP"
JSON_FILES = [
    BASE / "WORKSTREAM_MANIFEST.json",
    BASE / "data" / "source_manifest.json",
    BASE / "data" / "workstream_a" / "asset_index.json",
    BASE / "data" / "workstream_b" / "verification_model.json",
    BASE / "data" / "workstream_b" / "dtc_knowledge_base.json",
    BASE / "data" / "workstream_c" / "screen_specs.json",
    BASE / "data" / "workstream_d" / "iran_vehicle_coverage.json",
]
EXPECTED_SCREENS = {
    "vehicle_identification",
    "obd_connection",
    "live_sensor_dashboard",
    "dtc_fault_list",
    "component_map",
    "fault_explanation",
    "diagnostic_report",
}
DTC_RE = re.compile(r"^[PCBU][0-9A-F]{4}$")


def load(path: Path, errors: list[str]) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        errors.append(f"missing file: {path.relative_to(ROOT)}")
    except json.JSONDecodeError as exc:
        errors.append(f"invalid JSON {path.relative_to(ROOT)}: {exc}")
    return None


def check_a(errors: list[str]) -> None:
    path = BASE / "data" / "workstream_a" / "asset_index.json"
    data = load(path, errors)
    if not isinstance(data, dict):
        return
    acq = data.get("acquired_assets") or []
    for item in acq:
        aid = item.get("asset_id", "?")
        if item.get("acquisition_status") != "acquired_existing_in_repo":
            errors.append(f"A {aid}: acquired record must be acquired_existing_in_repo")
        if not item.get("sha256"):
            errors.append(f"A {aid}: acquired record needs sha256")
        if not item.get("local_path") or not (ROOT / item["local_path"]).is_file():
            errors.append(f"A {aid}: local_path missing on disk")
        if not item.get("metadata_path") or not (ROOT / item["metadata_path"]).is_file():
            errors.append(f"A {aid}: metadata_path missing on disk")
        if item.get("compatibility_state") not in {"A", "B", "C"}:
            errors.append(f"A {aid}: compatibility_state must be A, B or C")
    cands = data.get("discovered_candidates") or []
    for item in cands:
        cid = item.get("candidate_id", "?")
        if item.get("acquisition_status") != "discovered_only":
            errors.append(f"A {cid}: candidate must be discovered_only")
        if item.get("sha256") is not None:
            errors.append(f"A {cid}: candidate sha256 must be null (not downloaded)")
        if item.get("validation_status") != "not_downloaded":
            errors.append(f"A {cid}: candidate validation_status must be not_downloaded")
        if not item.get("source_url"):
            errors.append(f"A {cid}: candidate needs source_url")
    counts = data.get("counts") or {}
    if counts.get("candidates_acquired_by_this_workstream") != 0:
        errors.append("A: candidates_acquired_by_this_workstream must be 0")
    if counts.get("priority_acquired_records_in_this_file") != len(acq):
        errors.append(f"A: priority_acquired_records_in_this_file ({counts.get('priority_acquired_records_in_this_file')}) != acquired_assets length ({len(acq)})")
    if counts.get("discovered_candidates_in_this_file") != len(cands):
        errors.append(f"A: discovered_candidates_in_this_file ({counts.get('discovered_candidates_in_this_file')}) != discovered_candidates length ({len(cands)})")
    total = (counts.get("existing_diagnostic_assets_by_group") or {})
    if total and counts.get("existing_diagnostic_assets_in_repo") != sum(total.values()):
        errors.append("A: existing_diagnostic_assets_in_repo does not equal the sum of its groups")


def check_b(errors: list[str]) -> None:
    path = BASE / "data" / "workstream_b" / "dtc_knowledge_base.json"
    data = load(path, errors)
    if not isinstance(data, dict):
        return
    records = data.get("records") or []
    seen: set[str] = set()
    required = [
        "code", "description", "category", "system", "subsystem", "related_components",
        "common_symptoms", "possible_causes", "recommended_diagnostic_tests",
        "source_refs", "evidence_quality", "verification_status", "confirmed_fault",
    ]
    for record in records:
        code = record.get("code", "?")
        for key in required:
            if key not in record:
                errors.append(f"B {code}: missing key {key}")
        if not DTC_RE.match(str(code)):
            errors.append(f"B {code}: DTC must be 5 characters like P0300")
        if code in seen:
            errors.append(f"B {code}: duplicate DTC")
        seen.add(code)
        if record.get("confirmed_fault") is not None:
            errors.append(f"B {code}: confirmed_fault must be null (no vehicle verification performed)")
        for cause in record.get("possible_causes") or []:
            if cause.get("confirmed") is not False:
                errors.append(f"B {code}: every possible cause must have confirmed=false")
            if not cause.get("cause"):
                errors.append(f"B {code}: cause without text")
        for test in record.get("recommended_diagnostic_tests") or []:
            if not test.get("test") or not test.get("expected"):
                errors.append(f"B {code}: diagnostic test needs test and expected")
        if not record.get("source_refs"):
            errors.append(f"B {code}: needs source_refs")
        if not record.get("verification_status"):
            errors.append(f"B {code}: needs verification_status")
    if data.get("scope", {}).get("code_count") != len(records):
        errors.append(f"B: scope.code_count ({data.get('scope', {}).get('code_count')}) != records length ({len(records)})")


def check_c(errors: list[str]) -> None:
    path = BASE / "data" / "workstream_c" / "screen_specs.json"
    data = load(path, errors)
    if not isinstance(data, dict):
        return
    screens = data.get("screens") or []
    ids = {s.get("screen_id") for s in screens}
    if ids != EXPECTED_SCREENS:
        errors.append(f"C: screen ids mismatch: {sorted(ids)}")
    for screen in screens:
        sid = screen.get("screen_id", "?")
        for key in ("title", "purpose", "entry", "layout", "components", "data_bindings", "states", "actions", "acceptance_criteria"):
            if not screen.get(key):
                errors.append(f"C {sid}: missing {key}")
        if not screen.get("evidence_rules"):
            errors.append(f"C {sid}: missing evidence_rules")


def check_d(errors: list[str]) -> None:
    path = BASE / "data" / "workstream_d" / "iran_vehicle_coverage.json"
    data = load(path, errors)
    if not isinstance(data, dict):
        return
    records = data.get("vehicles") or []
    ids: set[str] = set()
    group_counts: dict[str, int] = {}
    with_engines = 0
    with_ecus = 0
    with_protocols = 0
    with_generation = 0
    for record in records:
        vid = record.get("vehicle_id", "?")
        if vid in ids:
            errors.append(f"D {vid}: duplicate vehicle_id")
        ids.add(vid)
        group_counts[record.get("manufacturer_group")] = group_counts.get(record.get("manufacturer_group"), 0) + 1
        if record.get("engines"):
            with_engines += 1
        if record.get("ecu_variants"):
            with_ecus += 1
        if record.get("supported_protocols"):
            with_protocols += 1
        if (record.get("generation") or {}).get("value") is not None:
            with_generation += 1
        for key in ("make", "manufacturer_group", "model", "generation", "engines", "ecu_variants", "supported_protocols", "evidence_refs", "compatibility_claim"):
            if key not in record:
                errors.append(f"D {vid}: missing {key}")
        if record.get("compatibility_claim") != "none":
            errors.append(f"D {vid}: compatibility_claim must be none")
        for engine in record.get("engines") or []:
            if not engine.get("evidence_ref"):
                errors.append(f"D {vid}: engine without evidence_ref")
        for ecu in record.get("ecu_variants") or []:
            if not ecu.get("evidence_ref"):
                errors.append(f"D {vid}: ECU variant without evidence_ref")
        for proto in record.get("supported_protocols") or []:
            if not proto.get("evidence_ref"):
                errors.append(f"D {vid}: protocol without evidence_ref")
        if not record.get("evidence_refs"):
            errors.append(f"D {vid}: needs at least one evidence_ref")
    counts = data.get("counts") or {}
    if counts.get("vehicles") != len(records):
        errors.append(f"D: counts.vehicles ({counts.get('vehicles')}) != vehicles length ({len(records)})")
    if (counts.get("by_group") or {}) != group_counts:
        errors.append(f"D: counts.by_group {counts.get('by_group')} != actual {group_counts}")
    if counts.get("with_engine_evidence") != with_engines:
        errors.append(f"D: with_engine_evidence ({counts.get('with_engine_evidence')}) != actual ({with_engines})")
    if counts.get("with_ecu_variant_evidence") != with_ecus:
        errors.append(f"D: with_ecu_variant_evidence ({counts.get('with_ecu_variant_evidence')}) != actual ({with_ecus})")
    if counts.get("with_protocol_evidence") != with_protocols:
        errors.append(f"D: with_protocol_evidence ({counts.get('with_protocol_evidence')}) != actual ({with_protocols})")
    if counts.get("with_generation_evidence") != with_generation:
        errors.append(f"D: with_generation_evidence ({counts.get('with_generation_evidence')}) != actual ({with_generation})")


def main() -> int:
    errors: list[str] = []
    for path in JSON_FILES:
        load(path, errors)
    check_a(errors)
    check_b(errors)
    check_c(errors)
    check_d(errors)
    if errors:
        print(f"FAILED: {len(errors)} problem(s)")
        for error in errors:
            print(f"- {error}")
        return 1
    print("OK: OBD diagnostics preparation datasets passed structural checks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
