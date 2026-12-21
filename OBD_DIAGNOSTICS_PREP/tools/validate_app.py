#!/usr/bin/env python3
"""Validate the read-only OBD diagnostics app and its data wiring.

Checks the Step 1 page (OBD_DIAGNOSTICS_PREP/app/index.html) against the
preparation datasets it reads. Standard library only, so it runs in the
dedicated OBD workflow without extra packages.

It verifies that:
- every DATA_PATHS entry in the page is a relative path that exists and parses;
- the app declares the expected data bindings (vehicles, matrix, KB, assets,
  coverage, audit, relationships, specs, verification, repo index);
- the evidence-rule labels the UI must show are present in the page;
- no adapter API or remote script is used in Step 1;
- the back-end honesty invariants hold on the files the page reads.

It does not render HTML or execute JavaScript; browser verification is
separate. Exit code 0 when every check passes, 1 otherwise.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP_DIR = ROOT / "OBD_DIAGNOSTICS_PREP" / "app"
APP_HTML = APP_DIR / "index.html"

REQUIRED_IDS = {
    "vehicles", "matrix", "kb", "assets", "coverage", "audit",
    "relationships", "specs", "verification", "repoIndex",
}

REQUIRED_MARKERS = [
    "Possible cause — not confirmed",
    "No vehicle-verified findings recorded.",
    "Selected by user — not verified by VIN",
    "No generic explanation is recorded for this code",
    "Visual reference only — not a fitment or wiring claim",
    "Discovered only — not downloaded",
    "This report records what was read",
    "Marked by user — not read from an ECU",
    "compatibility state C",
    "No adapter connected",
    "No placeholder model",
    "No stored visual asset",
    "confirmed_fault: null",
    "VIN decoder not configured",
    "Data load error",
]

FORBIDDEN_RUNTIME = [
    "navigator.serial", "navigator.bluetooth", "requestPort(",
    "getUserMedia", "<script src=", "fetch('http", 'fetch("http',
]


def main() -> int:
    errors: list[str] = []
    checks: list[str] = []

    if not APP_HTML.is_file():
        print("ERROR: missing OBD_DIAGNOSTICS_PREP/app/index.html")
        return 1
    html = APP_HTML.read_text(encoding="utf-8")
    checks.append("app page exists")

    match = re.search(r"const DATA_PATHS = \{(.*?)\};", html, re.S)
    if not match:
        print("ERROR: DATA_PATHS block not found in app page")
        return 1
    pairs = dict(re.findall(r"(\w+): '([^']+)'", match.group(1)))
    missing_ids = sorted(REQUIRED_IDS - set(pairs))
    if missing_ids:
        errors.append("missing DATA_PATHS ids: " + ", ".join(missing_ids))
    if not missing_ids:
        checks.append("all required data bindings are declared")

    data: dict[str, object] = {}
    for key, rel in pairs.items():
        if rel.startswith("/") or "://" in rel:
            errors.append(f"DATA_PATHS[{key}] is not a relative path: {rel}")
            continue
        path = (APP_DIR / rel).resolve()
        try:
            path.relative_to(ROOT.resolve())
        except ValueError:
            errors.append(f"DATA_PATHS[{key}] resolves outside the repository: {rel}")
            continue
        if not path.is_file():
            errors.append(f"DATA_PATHS[{key}] file missing: {rel} -> {path}")
            continue
        try:
            data[key] = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"DATA_PATHS[{key}] invalid JSON: {exc}")
    if not errors:
        checks.append(f"all {len(pairs)} bound data files exist and parse as JSON")

    for marker in REQUIRED_MARKERS:
        if marker not in html:
            errors.append(f"app page is missing required evidence label: {marker}")
    if not any(e.startswith("app page is missing") for e in errors):
        checks.append("required evidence labels present in the UI")

    for token in FORBIDDEN_RUNTIME:
        if token in html:
            errors.append(f"Step 1 page should not use adapter/remote API: {token}")
    if not any("adapter/remote API" in e for e in errors):
        checks.append("no adapter API or remote script in the Step 1 page")

    # Back-end invariants on the files the UI reads.
    if "kb" in data and "relationships" in data and "coverage" in data:
        kb = data["kb"]
        rel = data["relationships"]
        cov = data["coverage"]
        records = kb.get("records", []) if isinstance(kb, dict) else []
        if len(records) != 454:
            errors.append(f"KB record count is {len(records)}, expected 454")
        if any(r.get("confirmed_fault") is not None for r in records):
            errors.append("KB has a record with confirmed_fault not null")
        if any(c.get("confirmed") is not False for r in records for c in r.get("possible_causes", [])):
            errors.append("KB has a possible cause with confirmed not false")
        codes = [r.get("code") for r in records]
        if len(codes) != len(set(codes)):
            errors.append("KB has duplicate DTC codes")
        rel_codes = {r.get("code") for r in (rel.get("relationships", []) if isinstance(rel, dict) else [])}
        if rel_codes != set(codes):
            errors.append("dtc_relationships codes do not match the Phase 2 KB codes")
        coverage = cov.get("coverage", {}) if isinstance(cov, dict) else {}
        if coverage.get("expanded_records") != len(records):
            errors.append("dtc_coverage_report expanded_records does not match the KB")
        if not errors:
            checks.append("KB, relationships and coverage match (454 records, every cause unconfirmed)")

    if "vehicles" in data and "matrix" in data:
        vehicles = data["vehicles"]
        matrix = data["matrix"]
        v_list = vehicles.get("vehicles", []) if isinstance(vehicles, dict) else []
        m_list = matrix.get("vehicles", []) if isinstance(matrix, dict) else []
        v_ids = {v.get("vehicle_id") for v in v_list}
        m_ids = {v.get("vehicle_id") for v in m_list}
        if len(v_list) != 37:
            errors.append(f"Workstream D vehicle count is {len(v_list)}, expected 37")
        if v_ids != m_ids:
            errors.append("compatibility matrix vehicle ids do not match Workstream D")
        if any(v.get("compatibility_claimed") is not False for v in m_list):
            errors.append("compatibility matrix has compatibility_claimed not false")
        if (matrix.get("counts") or {}).get("compatibility_claims") != 0:
            errors.append("compatibility matrix compatibility_claims is not 0")
        proto = (vehicles.get("protocol_research") or {}) if isinstance(vehicles, dict) else {}
        if not proto.get("generic_standards"):
            errors.append("Workstream D protocol_research.generic_standards is empty")
        if not errors:
            checks.append("vehicle records and compatibility matrix match (37 vehicles, 0 compatibility claims)")

    if "assets" in data and "audit" in data:
        assets = data["assets"]
        audit = data["audit"]
        acq = assets.get("acquired_assets", []) if isinstance(assets, dict) else []
        cands = assets.get("discovered_candidates", []) if isinstance(assets, dict) else []
        if any(a.get("acquisition_status") != "acquired_existing_in_repo" for a in acq):
            errors.append("Workstream A acquired asset with acquisition_status != acquired_existing_in_repo")
        if any(c.get("acquisition_status") != "discovered_only" or c.get("sha256") is not None
               or c.get("validation_status") != "not_downloaded" for c in cands):
            errors.append("Workstream A candidate violates discovered-only/sha256-null/not_downloaded")
        counts = audit.get("counts", {}) if isinstance(audit, dict) else {}
        audit_assets = audit.get("assets", []) if isinstance(audit, dict) else []
        if counts.get("total_diagnostic_assets") != 1054 or len(audit_assets) != 1054:
            errors.append("asset audit does not cover 1,054 diagnostic assets")
        if not errors:
            checks.append(f"asset index separates {len(acq)} acquired records and {len(cands)} discovered-only candidates")

    if "specs" in data and "verification" in data:
        specs = data["specs"]
        screens = specs.get("screens", []) if isinstance(specs, dict) else []
        if len(screens) != 7:
            errors.append(f"screen_specs has {len(screens)} screens, expected 7")
        live = next((s for s in screens if s.get("screen_id") == "live_sensor_dashboard"), None)
        if not live or not any(isinstance(b.get("pids"), list) and b.get("pids") for b in live.get("data_bindings", [])):
            errors.append("screen_specs live screen has no default PID binding")
        model = (data["verification"] or {}).get("fault_confirmation_model", {}) if isinstance(data["verification"], dict) else {}
        if not model.get("confirmation_statuses"):
            errors.append("verification_model fault confirmation statuses missing")
        if not errors:
            checks.append("UX screen contracts (7 screens) and confirmation model are present")

    for check in checks:
        print(f"OK: {check}")
    for error in errors:
        print(f"ERROR: {error}")
    print(f"App wiring validation {'PASSED' if not errors else 'FAILED'}: "
          f"{len(checks)} checks, {len(errors)} errors")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
