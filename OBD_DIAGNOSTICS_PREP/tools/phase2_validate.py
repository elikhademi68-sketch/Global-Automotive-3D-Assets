#!/usr/bin/env python3
"""Phase 2 validation for the OBD diagnostics preparation workstream.

Runs with Python 3.10+ and the `jsonschema` package (installed in the dedicated
GitHub Actions workflow). It validates every preparation JSON dataset against
its schema, checks internal references, duplicate ids, count consistency and the
evidence rules (possible causes never confirmed; candidates never acquired;
compatibility never claimed).

Writes:
  OBD_DIAGNOSTICS_PREP/phase2/validation_report.json
  OBD_DIAGNOSTICS_PREP/phase2/VALIDATION_REPORT.md

Exit code 0 when there are no errors; 1 when any error is found.
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "OBD_DIAGNOSTICS_PREP"
OUT_DIR = BASE / "phase2"

SCHEMA_MAP = [
    ("OBD_DIAGNOSTICS_PREP/data/workstream_a/asset_index.json", "OBD_DIAGNOSTICS_PREP/schemas/workstream_a_asset_index.schema.json", "phase1"),
    ("OBD_DIAGNOSTICS_PREP/data/workstream_b/dtc_knowledge_base.json", "OBD_DIAGNOSTICS_PREP/schemas/workstream_b_dtc_kb.schema.json", "phase1"),
    ("OBD_DIAGNOSTICS_PREP/data/workstream_c/screen_specs.json", "OBD_DIAGNOSTICS_PREP/schemas/workstream_c_screen_specs.schema.json", "phase1"),
    ("OBD_DIAGNOSTICS_PREP/data/workstream_d/iran_vehicle_coverage.json", "OBD_DIAGNOSTICS_PREP/schemas/workstream_d_iran_vehicles.schema.json", "phase1"),
    ("OBD_DIAGNOSTICS_PREP/data/workstream_b/dtc_knowledge_base_phase2.json", "OBD_DIAGNOSTICS_PREP/schemas/phase2_dtc_kb.schema.json", "phase2"),
    ("OBD_DIAGNOSTICS_PREP/data/phase2/asset_intelligence_audit.json", "OBD_DIAGNOSTICS_PREP/schemas/phase2_asset_audit.schema.json", "phase2"),
    ("OBD_DIAGNOSTICS_PREP/data/phase2/dtc_relationships.json", "OBD_DIAGNOSTICS_PREP/schemas/phase2_dtc_relationships.schema.json", "phase2"),
    ("OBD_DIAGNOSTICS_PREP/data/phase2/compatibility_evidence_matrix.json", "OBD_DIAGNOSTICS_PREP/schemas/phase2_compatibility_matrix.schema.json", "phase2"),
    ("OBD_DIAGNOSTICS_PREP/data/phase2/dtc_coverage_report.json", "OBD_DIAGNOSTICS_PREP/schemas/phase2_dtc_coverage.schema.json", "phase2"),
    ("OBD_DIAGNOSTICS_PREP/WORKSTREAM_MANIFEST.json", "OBD_DIAGNOSTICS_PREP/schemas/workstream_manifest.schema.json", "meta"),
    ("OBD_DIAGNOSTICS_PREP/data/source_manifest.json", "OBD_DIAGNOSTICS_PREP/schemas/source_manifest.schema.json", "meta"),
    ("OBD_DIAGNOSTICS_PREP/data/workstream_b/verification_model.json", "OBD_DIAGNOSTICS_PREP/schemas/verification_model.schema.json", "meta"),
]
EXPECTED_SCREENS = {
    "vehicle_identification", "obd_connection", "live_sensor_dashboard",
    "dtc_fault_list", "component_map", "fault_explanation", "diagnostic_report",
}
DTC_RE = re.compile(r"^[PCBU][0-9A-F]{4}$")
CONFIDENCE = {"high", "medium", "low", "none"}


class Report:
    def __init__(self) -> None:
        self.errors: list[dict[str, str]] = []
        self.warnings: list[dict[str, str]] = []
        self.checks: list[dict[str, Any]] = []
        self.schema_results: list[dict[str, Any]] = []
        self.files: dict[str, Any] = {}

    def error(self, check: str, message: str) -> None:
        self.errors.append({"check": check, "message": message})

    def warn(self, check: str, message: str) -> None:
        self.warnings.append({"check": check, "message": message})

    def load(self, rel_path: str, check: str) -> Any:
        path = ROOT / rel_path
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            self.error(check, f"missing file: {rel_path}")
            return None
        except json.JSONDecodeError as exc:
            self.error(check, f"invalid JSON {rel_path}: {exc}")
            return None
        self.files[rel_path] = data
        return data

    def check(self, check_id: str, title: str, ok: bool, detail: str = "") -> None:
        self.checks.append({"check_id": check_id, "title": title, "status": "passed" if ok else "failed", "detail": detail})


def validate_schemas(report: Report) -> None:
    for rel_data, rel_schema, phase in SCHEMA_MAP:
        data = report.load(rel_data, "schemas")
        schema_path = ROOT / rel_schema
        result: dict[str, Any] = {"file": rel_data, "schema": rel_schema, "phase": phase, "status": "unknown", "errors": []}
        if not schema_path.is_file():
            report.error("schemas", f"missing schema: {rel_schema}")
            result["status"] = "failed"
            result["errors"].append(f"missing schema: {rel_schema}")
            report.schema_results.append(result)
            continue
        try:
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            Draft202012Validator.check_schema(schema)
        except Exception as exc:  # noqa: BLE001
            report.error("schemas", f"invalid schema {rel_schema}: {exc}")
            result["status"] = "failed"
            result["errors"].append(str(exc))
            report.schema_results.append(result)
            continue
        if data is None:
            result["status"] = "failed"
            result["errors"].append("data file missing or invalid JSON")
            report.schema_results.append(result)
            continue
        validator = Draft202012Validator(schema)
        issues = sorted(validator.iter_errors(data), key=lambda e: list(e.absolute_path))
        if issues:
            result["status"] = "failed"
            for issue in issues[:40]:
                loc = "/".join(str(p) for p in issue.absolute_path) or "<root>"
                result["errors"].append(f"{loc}: {issue.message}")
                report.error("schemas", f"{rel_data} [{loc}] against {rel_schema}: {issue.message}")
            if len(issues) > 40:
                result["errors"].append(f"... {len(issues) - 40} more schema errors")
        else:
            result["status"] = "passed"
        report.schema_results.append(result)


def all_asset_ids(report: Report) -> set[str]:
    ids: set[str] = set()
    index_path = ROOT / "ASSET_INDEX.json"
    if index_path.is_file():
        try:
            index = json.loads(index_path.read_text(encoding="utf-8"))
            for asset in index.get("assets", []):
                if isinstance(asset, dict) and asset.get("asset_id"):
                    ids.add(asset["asset_id"])
        except json.JSONDecodeError as exc:
            report.warn("references", f"could not parse ASSET_INDEX.json: {exc}")
    a = report.files.get("OBD_DIAGNOSTICS_PREP/data/workstream_a/asset_index.json") or {}
    for item in list(a.get("acquired_assets") or []) + list(a.get("discovered_candidates") or []):
        if item.get("asset_id"):
            ids.add(item["asset_id"])
        if item.get("candidate_id"):
            ids.add(item["candidate_id"])
    return ids


def check_phase1(report: Report) -> None:
    source_ids = {s.get("source_id") for s in (report.files.get("OBD_DIAGNOSTICS_PREP/data/source_manifest.json") or {}).get("sources", [])}
    asset_ids = all_asset_ids(report)

    a = report.files.get("OBD_DIAGNOSTICS_PREP/data/workstream_a/asset_index.json") or {}
    acq = a.get("acquired_assets") or []
    cands = a.get("discovered_candidates") or []
    ids_seen: set[str] = set()
    for item in acq:
        aid = item.get("asset_id", "?")
        if aid in ids_seen:
            report.error("duplicate_ids", f"Workstream A acquired asset duplicate: {aid}")
        ids_seen.add(aid)
        for key in ("source_url", "creator", "licence", "file_format", "sha256", "validation_status", "local_path", "metadata_path"):
            if not item.get(key):
                report.error("missing_fields", f"Workstream A acquired {aid}: missing {key}")
        if item.get("local_path") and not (ROOT / item["local_path"]).is_file():
            report.error("references", f"Workstream A acquired {aid}: local_path missing {item['local_path']}")
        if item.get("metadata_path") and not (ROOT / item["metadata_path"]).is_file():
            report.error("references", f"Workstream A acquired {aid}: metadata_path missing {item['metadata_path']}")
    cids: set[str] = set()
    for item in cands:
        cid = item.get("candidate_id", "?")
        if cid in cids:
            report.error("duplicate_ids", f"Workstream A candidate duplicate: {cid}")
        cids.add(cid)
        if item.get("acquisition_status") != "discovered_only" or item.get("sha256") is not None or item.get("validation_status") != "not_downloaded":
            report.error("asset_rules", f"Workstream A candidate {cid}: must be discovered_only, sha256 null, not_downloaded")
    counts = a.get("counts") or {}
    if counts.get("existing_diagnostic_assets_in_repo") != 1054:
        report.error("counts", f"Workstream A expected 1054 diagnostic assets, got {counts.get('existing_diagnostic_assets_in_repo')}")
    by_group = counts.get("existing_diagnostic_assets_by_group") or {}
    if counts.get("existing_diagnostic_assets_in_repo") != sum(by_group.values()):
        report.error("counts", "Workstream A existing_diagnostic_assets_in_repo != sum(existing_diagnostic_assets_by_group)")
    diagnostic_groups_total = sum(g.get("stored_asset_count", 0) for g in a.get("diagnostic_groups") or [])
    if diagnostic_groups_total != counts.get("existing_diagnostic_assets_in_repo"):
        report.error("counts", f"Workstream A diagnostic_groups sum ({diagnostic_groups_total}) != total ({counts.get('existing_diagnostic_assets_in_repo')})")
    if counts.get("priority_acquired_records_in_this_file") != len(acq):
        report.error("counts", "Workstream A priority_acquired_records_in_this_file != acquired_assets length")
    if counts.get("discovered_candidates_in_this_file") != len(cands):
        report.error("counts", "Workstream A discovered_candidates_in_this_file != discovered_candidates length")
    report.check("phase1_asset_index", "Workstream A index counts, acquired/candidate separation and references", not any(e["check"] in {"counts", "asset_rules", "duplicate_ids"} for e in report.errors if "Workstream A" in e["message"]), "")

    for name in ["OBD_DIAGNOSTICS_PREP/data/workstream_b/dtc_knowledge_base.json", "OBD_DIAGNOSTICS_PREP/data/workstream_b/dtc_knowledge_base_phase2.json"]:
        kb = report.files.get(name) or {}
        records = kb.get("records") or []
        seen: set[str] = set()
        for rec in records:
            code = rec.get("code", "?")
            if not DTC_RE.match(str(code)):
                report.error("dtc_rules", f"{name} {code}: invalid DTC format")
            if code in seen:
                report.error("duplicate_ids", f"{name}: duplicate DTC {code}")
            seen.add(code)
            if rec.get("confirmed_fault") is not None:
                report.error("dtc_rules", f"{name} {code}: confirmed_fault must be null")
            for cause in rec.get("possible_causes") or []:
                if cause.get("confirmed") is not False:
                    report.error("dtc_rules", f"{name} {code}: cause must have confirmed=false")
            for test in rec.get("recommended_diagnostic_tests") or []:
                if not test.get("test") or not test.get("expected"):
                    report.error("dtc_rules", f"{name} {code}: test needs test and expected")
            for ref in rec.get("source_refs") or []:
                if ref not in source_ids:
                    report.error("references", f"{name} {code}: source_ref missing from manifest: {ref}")
            for comp in rec.get("related_components") or []:
                for aid in comp.get("example_asset_ids") or []:
                    if aid not in asset_ids:
                        report.error("references", f"{name} {code}: example_asset_id not found in repository index: {aid}")
        scope = kb.get("scope") or {}
        if scope.get("code_count") != len(records):
            report.error("counts", f"{name}: scope.code_count != records length")
        report.check(f"dtc_kb_{'base' if 'phase2' not in name else 'phase2'}", f"DTC rules and references in {name}", True, f"{len(records)} records")

    c = report.files.get("OBD_DIAGNOSTICS_PREP/data/workstream_c/screen_specs.json") or {}
    screens = c.get("screens") or []
    sids = {s.get("screen_id") for s in screens}
    if sids != EXPECTED_SCREENS or len(screens) != 7:
        report.error("ux_rules", f"expected exactly 7 screens, got {sorted(sids)}")
    for screen in screens:
        sid = screen.get("screen_id")
        for key in ("title", "purpose", "entry", "layout", "components", "data_bindings", "states", "actions", "acceptance_criteria", "evidence_rules"):
            if not screen.get(key):
                report.error("ux_rules", f"screen {sid}: missing {key}")
        for binding in screen.get("data_bindings") or []:
            text = str(binding.get("source", ""))
            for token in re.findall(r"[A-Za-z0-9_./-]+\.json", text):
                path_part = token.split("#")[0]
                if "/" in path_part and not (ROOT / path_part).is_file():
                    report.error("references", f"screen {sid}: data binding file missing: {path_part}")
    report.check("ux_screens", "Seven UX screens and data-binding files", not any(e["check"] == "ux_rules" for e in report.errors), f"{len(screens)} screens")

    d = report.files.get("OBD_DIAGNOSTICS_PREP/data/workstream_d/iran_vehicle_coverage.json") or {}
    vehicles = d.get("vehicles") or []
    group_counts: dict[str, int] = {}
    vids: set[str] = set()
    with_engine = with_ecu = with_proto = with_gen = 0
    for vehicle in vehicles:
        vid = vehicle.get("vehicle_id", "?")
        if vid in vids:
            report.error("duplicate_ids", f"Workstream D duplicate vehicle_id: {vid}")
        vids.add(vid)
        group_counts[vehicle.get("manufacturer_group")] = group_counts.get(vehicle.get("manufacturer_group"), 0) + 1
        if vehicle.get("engines"):
            with_engine += 1
        if vehicle.get("ecu_variants"):
            with_ecu += 1
        if vehicle.get("supported_protocols"):
            with_proto += 1
        if (vehicle.get("generation") or {}).get("value") is not None:
            with_gen += 1
        if vehicle.get("compatibility_claim") != "none":
            report.error("vehicle_rules", f"Workstream D {vid}: compatibility_claim must be none")
        for ref in vehicle.get("evidence_refs") or []:
            if ref not in source_ids:
                report.error("references", f"Workstream D {vid}: evidence_ref missing from manifest: {ref}")
        for item in list(vehicle.get("engines") or []) + list(vehicle.get("ecu_variants") or []) + list(vehicle.get("supported_protocols") or []):
            ref = item.get("evidence_ref")
            if not ref:
                report.error("vehicle_rules", f"Workstream D {vid}: evidence item without evidence_ref")
            elif ref not in source_ids:
                report.error("references", f"Workstream D {vid}: evidence_ref missing from manifest: {ref}")
        existing = vehicle.get("existing_record")
        if existing and not (ROOT / existing).is_file():
            report.error("references", f"Workstream D {vid}: existing_record missing: {existing}")
    dcounts = d.get("counts") or {}
    if dcounts.get("vehicles") != len(vehicles):
        report.error("counts", "Workstream D counts.vehicles != vehicles length")
    if dcounts.get("by_group") != group_counts:
        report.error("counts", f"Workstream D counts.by_group {dcounts.get('by_group')} != {group_counts}")
    for key, actual in (("with_engine_evidence", with_engine), ("with_ecu_variant_evidence", with_ecu), ("with_protocol_evidence", with_proto), ("with_generation_evidence", with_gen)):
        if dcounts.get(key) != actual:
            report.error("counts", f"Workstream D counts.{key} ({dcounts.get(key)}) != actual ({actual})")
    report.check("vehicle_coverage", "Workstream D counts, duplicate ids and evidence refs", not any(e["check"] in {"vehicle_rules", "counts"} for e in report.errors), f"{len(vehicles)} vehicles")


def check_phase2(report: Report) -> None:
    source_ids = {s.get("source_id") for s in (report.files.get("OBD_DIAGNOSTICS_PREP/data/source_manifest.json") or {}).get("sources", [])}
    asset_ids = all_asset_ids(report)

    kb2 = report.files.get("OBD_DIAGNOSTICS_PREP/data/workstream_b/dtc_knowledge_base_phase2.json") or {}
    recs2 = kb2.get("records") or []
    scope2 = kb2.get("scope") or {}
    if scope2.get("code_count") != len(recs2):
        report.error("counts", "Phase 2 KB scope.code_count != records length")
    if scope2.get("base_records") != 36:
        report.error("counts", "Phase 2 KB scope.base_records must be 36")
    base_codes = {r.get("code") for r in (report.files.get("OBD_DIAGNOSTICS_PREP/data/workstream_b/dtc_knowledge_base.json") or {}).get("records", [])}
    known_codes = {r.get("code") for r in recs2}
    if not base_codes.issubset(known_codes):
        report.error("dtc_rules", "Phase 2 KB does not include all 36 base codes")
    report.check("phase2_dtc_kb", "Phase 2 expanded DTC knowledge base includes base records and preserves possible-only causes", not any(e["check"] in {"dtc_rules", "counts"} for e in report.errors), f"{len(recs2)} records")

    rel = report.files.get("OBD_DIAGNOSTICS_PREP/data/phase2/dtc_relationships.json") or {}
    relationships = rel.get("relationships") or []
    rel_codes = [r.get("code") for r in relationships]
    if len(rel_codes) != len(set(rel_codes)):
        report.error("duplicate_ids", "dtc_relationships has duplicate codes")
    if set(rel_codes) != known_codes:
        report.error("dtc_relationships", "dtc_relationships codes must match the Phase 2 KB exactly")
    procedures = rel.get("procedures") or []
    proc_ids = {p.get("procedure_id") for p in procedures}
    for proc in procedures:
        for ref in proc.get("evidence_refs") or []:
            if ref not in source_ids:
                report.error("references", f"procedure {proc.get('procedure_id')}: evidence_ref missing: {ref}")
    for item in relationships:
        for pid in item.get("procedure_ids") or []:
            if pid not in proc_ids:
                report.error("dtc_relationships", f"{item.get('code')}: procedure_id not found: {pid}")
    report.check("dtc_relationships", "DTC relationships match the expanded KB and procedure ids", True, f"{len(relationships)} relationships, {len(procedures)} procedures")

    audit = report.files.get("OBD_DIAGNOSTICS_PREP/data/phase2/asset_intelligence_audit.json") or {}
    assets = audit.get("assets") or []
    if len(assets) != audit.get("counts", {}).get("total_diagnostic_assets"):
        report.error("asset_audit", "asset audit counts.total_diagnostic_assets != assets length")
    if audit.get("counts", {}).get("total_diagnostic_assets") != 1054:
        report.error("asset_audit", f"asset audit must cover 1054 assets, got {audit.get('counts', {}).get('total_diagnostic_assets')}")
    audit_ids = [a.get("asset_id") for a in assets]
    if len(audit_ids) != len(set(audit_ids)):
        report.error("duplicate_ids", "asset audit has duplicate asset ids")
    for item in assets:
        for key in ("asset_id", "category", "name", "acquisition_class", "usefulness", "useful_for_diagnostics", "compatibility_state", "licence", "accuracy_class", "validation_status"):
            if key not in item:
                report.error("asset_audit", f"asset audit {item.get('asset_id', '?')}: missing {key}")
                break
    report.check("asset_audit", "Asset intelligence audit covers 1054 diagnostic assets", not any(e["check"] == "asset_audit" for e in report.errors), f"{len(assets)} audited")

    matrix = report.files.get("OBD_DIAGNOSTICS_PREP/data/phase2/compatibility_evidence_matrix.json") or {}
    vehicles = matrix.get("vehicles") or []
    matrix_vids = [v.get("vehicle_id") for v in vehicles]
    d_vids = {v.get("vehicle_id") for v in (report.files.get("OBD_DIAGNOSTICS_PREP/data/workstream_d/iran_vehicle_coverage.json") or {}).get("vehicles", [])}
    if len(matrix_vids) != len(set(matrix_vids)):
        report.error("duplicate_ids", "compatibility matrix has duplicate vehicle ids")
    if set(matrix_vids) != d_vids:
        report.error("compatibility_matrix", "compatibility matrix vehicle ids must match Workstream D")
    for vehicle in vehicles:
        if vehicle.get("compatibility_claimed") is not False:
            report.error("compatibility_matrix", f"{vehicle.get('vehicle_id')}: compatibility_claimed must be false")
        for ev in list(vehicle.get("ecu_evidence") or []) + list(vehicle.get("protocol_evidence") or []):
            if ev.get("evidence_ref") not in source_ids:
                report.error("references", f"compatibility matrix {vehicle.get('vehicle_id')}: evidence_ref missing: {ev.get('evidence_ref')}")
            if ev.get("source_confidence") not in CONFIDENCE or ev.get("applicability_confidence") not in CONFIDENCE:
                report.error("compatibility_matrix", f"{vehicle.get('vehicle_id')}: invalid confidence level")
            if not ev.get("limitations"):
                report.error("compatibility_matrix", f"{vehicle.get('vehicle_id')}: evidence entry missing limitations")
    report.check("compatibility_matrix", "Compatibility matrix makes no compatibility claim and links every evidence entry to the source manifest", not any(e["check"] == "compatibility_matrix" for e in report.errors), f"{len(vehicles)} vehicles")

    cov = report.files.get("OBD_DIAGNOSTICS_PREP/data/phase2/dtc_coverage_report.json") or {}
    cov_counts = cov.get("coverage") or {}
    if cov_counts.get("expanded_records") != len(recs2):
        report.error("dtc_coverage", "DTC coverage expanded_records != Phase 2 KB records length")
    report.check("dtc_coverage", "DTC coverage report matches the expanded KB", not any(e["check"] == "dtc_coverage" for e in report.errors), "")

    # Manifest counts should reflect Phase 2 deliverables when present.
    manifest = report.files.get("OBD_DIAGNOSTICS_PREP/WORKSTREAM_MANIFEST.json") or {}
    phase2 = manifest.get("phase2") or {}
    if phase2:
        if phase2.get("status") not in {"validated", "validation_failed", "in_progress"}:
            report.warn("manifest", "WORKSTREAM_MANIFEST phase2.status is not a known status")
    else:
        report.warn("manifest", "WORKSTREAM_MANIFEST has no phase2 section yet")


def write_reports(report: Report) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()
    status = "passed" if not report.errors else "failed"
    payload = {
        "schema_version": "1.0",
        "workstream": "obd-ai-diagnostics-preparation",
        "phase": "phase2_validation",
        "generated_by": "OBD_DIAGNOSTICS_PREP/tools/phase2_validate.py",
        "generated_on": today,
        "evidence_date": "2026-12-18",
        "status": status,
        "summary": {
            "json_files_checked": len(SCHEMA_MAP),
            "schemas_checked": len(report.schema_results),
            "schema_failures": sum(1 for r in report.schema_results if r["status"] != "passed"),
            "errors": len(report.errors),
            "warnings": len(report.warnings),
            "checks": len(report.checks),
            "checks_failed": sum(1 for c in report.checks if c["status"] != "passed"),
        },
        "schema_results": report.schema_results,
        "checks": report.checks,
        "errors": report.errors,
        "warnings": report.warnings,
    }
    (OUT_DIR / "validation_report.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# Phase 2 Validation Report",
        "",
        f"Generated: {today}. Evidence date: 2026-12-18. Status: **{status.upper()}**.",
        "",
        "Generated by `OBD_DIAGNOSTICS_PREP/tools/phase2_validate.py` from the committed preparation data.",
        "No file was downloaded or re-hashed by this validator; it checks schemas, references, ids, counts and evidence rules.",
        "",
        "## Summary",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        f"| JSON files checked against schemas | {payload['summary']['json_files_checked']} |",
        f"| Schema validations passed / failed | {payload['summary']['schemas_checked'] - payload['summary']['schema_failures']} / {payload['summary']['schema_failures']} |",
        f"| Errors | {len(report.errors)} |",
        f"| Warnings | {len(report.warnings)} |",
        f"| Custom checks | {len(report.checks)} |",
        "",
        "## Schema results",
        "",
        "| Phase | File | Schema | Status |",
        "| --- | --- | --- | --- |",
    ]
    for result in report.schema_results:
        lines.append(f"| {result['phase']} | `{result['file']}` | `{result['schema']}` | {result['status']} |")
    lines += ["", "## Custom checks", "", "| Check | Status | Detail |", "| --- | --- | --- |"]
    for check in report.checks:
        lines.append(f"| {check['title']} | {check['status']} | {check.get('detail', '')} |")
    if report.errors:
        lines += ["", "## Errors", "", "| Check | Message |", "| --- | --- |"]
        for err in report.errors:
            lines.append(f"| {err['check']} | {err['message'].replace('|', '\\|')} |")
    if report.warnings:
        lines += ["", "## Warnings", "", "| Check | Message |", "| --- | --- |"]
        for warn in report.warnings:
            lines.append(f"| {warn['check']} | {warn['message'].replace('|', '\\|')} |")
    lines += [
        "",
        "## What this report does not prove",
        "",
        "- Schema and reference checks do not prove a GLB is visually correct, an ECU description is OEM-accurate or a vehicle is compatible.",
        "- OBDex and Wikipedia sources are secondary; per-code primary sources were not re-fetched here.",
        "- No OBD adapter or vehicle was read; protocol claims remain candidates for runtime detection.",
        "",
    ]
    (OUT_DIR / "VALIDATION_REPORT.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    report = Report()
    validate_schemas(report)
    check_phase1(report)
    check_phase2(report)
    write_reports(report)
    print(f"Phase 2 validation {'PASSED' if not report.errors else 'FAILED'}: "
          f"{len(report.errors)} errors, {len(report.warnings)} warnings, {len(report.schema_results)} schema checks")
    for err in report.errors[:20]:
        print(f"ERROR [{err['check']}] {err['message']}")
    for warn in report.warnings[:20]:
        print(f"WARN [{warn['check']}] {warn['message']}")
    return 0 if not report.errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
