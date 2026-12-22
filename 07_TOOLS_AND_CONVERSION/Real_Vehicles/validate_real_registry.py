#!/usr/bin/env python3
"""Automated validation for the Real Automotive GLB Master Collection registry.

Standard library only. Validates the curated source registry and every generated
milestone-1 output (source discovery, licensing, coverage, internal components,
shortlist, missing coverage and manifest). `--write` stores a passed/failed
validation report and, only when every check passes, marks milestone 1 as
complete-after-validation (the phase itself stays open).
"""
from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "07_TOOLS_AND_CONVERSION" / "Real_Vehicles"
DATA = BASE / "data"
REGISTRY = BASE / "source_registry.json"
EVIDENCE_DATE = "2026-12-21"
UNKNOWN_LICENCE_STATUSES = {
    "per_model_declared_unverified", "account_gated_unverified", "marketplace_per_model_unverified",
    "per_dataset_licence_tag_unverified", "not_stated_in_readme", "not_stated", "unverified",
}
LICENCE_STATUSES = {
    "verified_in_licence_file", "verified_on_source_page", "declared_by_source_catalogue",
    "per_model_verified_in_readme", "declared_by_github_license_api",
    "per_file_verified_via_api_extmetadata",
} | UNKNOWN_LICENCE_STATUSES
ACCESS_VALUES = {"direct_no_account", "public_web_account_not_required", "account_required",
                 "paid_account_required", "public_web_no_3d_download_verified", "public_web"}
SOURCE_CATEGORIES = {
    "github_sample_library", "github_mirror_public", "github_parts_library", "catalog_public",
    "public_asset_api", "dynamic_search", "community_model_library", "marketplace", "cad_library",
    "oem_portal",
}
REQUIRED_SOURCE_FIELDS = [
    "source_id", "name", "category", "url", "licence_status", "licence", "licence_evidence",
    "evidence_date", "commercial_use_allowed", "redistribution_allowed", "attribution_required",
    "access", "direct_download_verified", "formats", "contains_real_production_vehicles",
    "interior_coverage", "x_ray_suitability", "misleading_generic_model_risk", "acquisition_feasibility",
    "notes",
]
COMPONENT_GROUPS = [
    "body", "cabin_dashboard", "engine", "gearbox", "chassis", "suspension", "brakes", "wheels",
    "radiator_cooling", "exhaust", "battery_electrical", "interior_parts_separable",
]
OUTPUTS = {
    "source_discovery": "source_discovery.json", "licensing": "licensing_matrix.json",
    "vehicles": "vehicle_coverage_matrix.json", "internal": "internal_component_coverage.json",
    "shortlist": "acquisition_shortlist.json", "missing": "missing_coverage_report.json",
    "manifest": "manifest.json", "candidates": "candidates.json",
}


def load(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def load_discovery_module():
    spec = importlib.util.spec_from_file_location("real_discovery", BASE / "discover_real_sources.py")
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


class Validation:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.checks: list[tuple[str, bool]] = []

    def check(self, name: str, ok: bool, detail: str = "") -> None:
        self.checks.append((name, ok))
        if not ok:
            self.errors.append(f"{name}: {detail}" if detail else name)

    def require(self, cond: bool, name: str, detail: str = "") -> bool:
        self.check(name, cond, detail)
        return cond


def licence_known(name: object, refs: list[dict]) -> dict | None:
    if not isinstance(name, str) or not name.strip():
        return None
    import re
    wanted = re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()
    aliases = {"cc0": "cc0 1 0", "cc by 4": "cc by 4 0", "cc by 4 0": "cc by 4 0",
               "cc by sa 4 0": "cc by sa 4 0", "cc by nc 4 0": "cc by nc 4 0", "pd": "public domain",
               "apache 2 0": "apache 2 0", "mit": "mit", "public domain": "public domain"}
    wanted = aliases.get(wanted, wanted)
    for item in refs:
        if re.sub(r"[^a-z0-9]+", " ", str(item.get("id", "")).lower()).strip() == wanted:
            return item
    return None


def is_https(value: object) -> bool:
    return isinstance(value, str) and value.startswith("https://")


def validate() -> tuple[Validation, dict]:
    v = Validation()
    reg = load(REGISTRY)
    refs = reg.get("licence_reference") or []
    sources = reg.get("sources") or []

    v.require(isinstance(reg, dict) and reg.get("schema_version") == "1.0", "registry_schema_version")
    v.require(reg.get("phase") == "real_automotive_glb_master_collection", "registry_phase")
    v.require(reg.get("milestone") == "1", "registry_milestone")
    v.require(reg.get("component_groups") == COMPONENT_GROUPS, "registry_component_groups")
    v.require(all(isinstance(p, dict) and (ROOT / str(p.get("file") or "")).is_file()
                  for p in reg.get("project_vehicle_sources") or []), "registry_project_vehicle_sources")
    queries = reg.get("discovery_queries") or {}
    for key in ("github_repositories", "huggingface_datasets", "wikimedia_commons", "oem_press_pages"):
        v.require(isinstance(queries.get(key), list) and bool(queries.get(key)), f"registry_queries_{key}")
    v.require(len(sources) >= 20, "registry_source_count", f"only {len(sources)} sources")

    source_ids: list[str] = []
    for s in sources:
        sid = str(s.get("source_id") or "?")
        source_ids.append(sid)
        missing = [k for k in REQUIRED_SOURCE_FIELDS if k not in s]
        v.check(f"source_{sid}_fields", not missing, f"missing {missing}")
        v.check(f"source_{sid}_category", s.get("category") in SOURCE_CATEGORIES, str(s.get("category")))
        v.check(f"source_{sid}_url_https", is_https(s.get("url")), str(s.get("url")))
        v.check(f"source_{sid}_access", s.get("access") in ACCESS_VALUES, str(s.get("access")))
        status = s.get("licence_status")
        v.check(f"source_{sid}_licence_status", status in LICENCE_STATUSES, str(status))
        if is_https(s.get("licence_url")):
            pass
        else:
            v.check(f"source_{sid}_licence_url", s.get("licence_url") in (None, ""),
                    f"non-null licence_url must be https: {s.get('licence_url')}")
        if status in UNKNOWN_LICENCE_STATUSES or not s.get("licence"):
            v.check(f"source_{sid}_unknown_licence_nulls",
                    s.get("commercial_use_allowed") is None and s.get("redistribution_allowed") is None
                    and s.get("attribution_required") is None,
                    "unknown licence must not be marked permitted")
        else:
            rec = licence_known(s.get("licence"), refs)
            v.check(f"source_{sid}_licence_known", rec is not None, str(s.get("licence")))
            if rec:
                v.check(f"source_{sid}_licence_values",
                        s.get("commercial_use_allowed") == rec["commercial"]
                        and s.get("redistribution_allowed") == rec["redistribution"]
                        and s.get("attribution_required") == rec["attribution"],
                        "source licence booleans disagree with licence reference")
        v.check(f"source_{sid}_evidence", bool(str(s.get("licence_evidence") or "").strip())
                and s.get("evidence_date") == EVIDENCE_DATE, "missing licence evidence or evidence date")
        v.check(f"source_{sid}_formats", isinstance(s.get("formats"), list), "formats is not a list")
        v.check(f"source_{sid}_no_real_claim_from_name",
                s.get("contains_real_production_vehicles") in (False, None)
                or bool(str(s.get("notes") or "").strip()),
                "a true real-production claim needs evidence notes")
    v.require(len(source_ids) == len(set(source_ids)), "registry_unique_source_ids")

    for name, fname in OUTPUTS.items():
        v.check(f"output_{name}_exists", (DATA / fname).is_file(), str(DATA / fname))
    if v.errors:
        return v, {"schema_version": "1.0", "milestone": "1"}

    out = {k: load(DATA / fname) for k, fname in OUTPUTS.items()}
    discovery, licensing, vehicles, internal = out["source_discovery"], out["licensing"], out["vehicles"], out["internal"]
    shortlist, missing, manifest = out["shortlist"], out["missing"], out["manifest"]
    candidates = out["candidates"].get("candidates") or []

    v.require(discovery.get("phase") == reg["phase"] and discovery.get("milestone") == "1",
              "discovery_header")
    v.require(discovery.get("evidence_date") == EVIDENCE_DATE, "discovery_evidence_date")
    v.require({s["source_id"] for s in discovery.get("sources") or []} == set(source_ids),
              "discovery_covers_every_registered_source")
    for s in discovery.get("sources") or []:
        v.check(f"discovery_source_{s['source_id']}_check",
                isinstance(s.get("discovery_check"), dict), "missing discovery check record")

    # Candidate honesty checks: no download, no verification and no unknown-as-permitted.
    candidate_ids = []
    for c in candidates:
        cid = str(c.get("candidate_id") or "?")
        candidate_ids.append(cid)
        v.check(f"candidate_{cid}_not_downloaded",
                c.get("downloaded") is False
                and c.get("acquisition_status") == "discovered_only_not_downloaded",
                "candidate must stay discovered_only_not_downloaded")
        v.check(f"candidate_{cid}_not_verified", c.get("model_verified") is False,
                "candidate must not be marked model_verified")
        v.check(f"candidate_{cid}_real_claim",
                c.get("real_production_vehicle") in (False, None)
                or bool(c.get("verified_evidence")),
                "true real_production_vehicle claim needs verified_evidence")
        v.check(f"candidate_{cid}_xray_claim", c.get("x_ray_ready", False) is False,
                "milestone 1 must not claim X-Ray Ready before an acquired GLB inspection")
        v.check(f"candidate_{cid}_url", is_https(c.get("source_page_url")), str(c.get("source_page_url")))
        v.check(f"candidate_{cid}_licence_status",
                c.get("licence_status") in LICENCE_STATUSES, str(c.get("licence_status")))
        if c.get("licence_status") in UNKNOWN_LICENCE_STATUSES or not c.get("licence"):
            v.check(f"candidate_{cid}_unknown_nulls",
                    c.get("commercial_use_allowed") is None and c.get("redistribution_allowed") is None,
                    "unknown candidate licence must stay null")
        else:
            rec = licence_known(c.get("licence"), refs)
            if rec:
                v.check(f"candidate_{cid}_licence_values",
                        c.get("commercial_use_allowed") == rec["commercial"]
                        and c.get("redistribution_allowed") == rec["redistribution"]
                        and c.get("attribution_required") == rec["attribution"],
                        "candidate licence booleans disagree with licence reference")
            else:
                v.check(f"candidate_{cid}_unknown_licence_nulls",
                        c.get("commercial_use_allowed") is None
                        and c.get("redistribution_allowed") is None
                        and c.get("attribution_required") is None,
                        "a licence missing from the reference must not be marked permitted")
        v.check(f"candidate_{cid}_evidence",
                bool(str(c.get("licence_evidence") or "").strip()), "missing licence evidence")
    v.require(len(candidate_ids) == len(set(candidate_ids)), "unique_candidate_ids")

    # Licensing matrix.
    lsrc = licensing.get("sources") or []
    v.require(len(lsrc) == len(sources), "licensing_matrix_covers_every_source",
              f"{len(lsrc)} != {len(sources)}")
    for s in lsrc:
        sid = s.get("source_id")
        if s.get("licence_status") in UNKNOWN_LICENCE_STATUSES or not s.get("licence"):
            v.check(f"licensing_source_{sid}_nulls",
                    s.get("commercial_use_allowed") is None and s.get("redistribution_allowed") is None,
                    "unknown licence must not be permitted in licensing matrix")
        v.check(f"licensing_source_{sid}_evidence",
                bool(str(s.get("licence_evidence") or "").strip()), "missing licence evidence")

    # Recompute every project vehicle from the same data files.
    module = load_discovery_module()
    expected = [x["coverage_id"] for x in module.project_vehicles(reg)]
    expected_set = set(expected)
    v.require(bool(expected), "project_vehicles_present")
    v.require(vehicles.get("counts", {}).get("vehicles") == len(expected), "vehicle_matrix_count",
              f"{vehicles.get('counts', {}).get('vehicles')} != {len(expected)}")
    rows = vehicles.get("vehicles") or []
    row_ids = [r.get("coverage_id") for r in rows]
    v.require(set(row_ids) == expected_set, "vehicle_matrix_covers_every_project_vehicle")
    v.require(len(row_ids) == len(set(row_ids)), "vehicle_matrix_unique_ids")
    for r in rows:
        v.check(f"vehicle_{r.get('coverage_id')}_no_real_claim",
                r.get("real_model_found") is False
                and r.get("real_model_status") in {"not_found_in_checked_sources", "unverified_candidate_only"},
                "no real model may be claimed in milestone 1")
        v.check(f"vehicle_{r.get('coverage_id')}_no_xray",
                r.get("x_ray_ready") is False, "X-Ray Ready not allowed before acquired GLB inspection")

    # Internal component coverage matrix.
    v.require(internal.get("component_groups") == COMPONENT_GROUPS, "internal_component_groups")
    int_rows = internal.get("vehicles") or []
    int_ids = [r.get("coverage_id") for r in int_rows]
    v.require(set(int_ids) == expected_set, "internal_matrix_covers_every_project_vehicle")
    v.require(len(int_ids) == len(set(int_ids)), "internal_matrix_unique_ids")
    for r in int_rows:
        v.check(f"internal_{r.get('coverage_id')}_all_missing",
                r.get("present_groups") == [] and r.get("missing_groups") == COMPONENT_GROUPS,
                "milestone 1 has no inspected GLB, so every group stays missing")
        v.check(f"internal_{r.get('coverage_id')}_no_xray", r.get("x_ray_ready") is False,
                "no X-Ray Ready claim before GLB inspection")

    # Shortlist honesty.
    for s in shortlist.get("sources") or []:
        if s.get("acquisition_ready") is True:
            v.check(f"shortlist_source_{s.get('source_id')}_evidence",
                    bool(str(s.get("reason") or "").strip()) and s.get("commercial_use_allowed") is not None
                    and s.get("redistribution_allowed") is not None,
                    "acquisition-ready source needs clear licence values and a reason")
    for c in shortlist.get("candidates") or []:
        v.check(f"shortlist_candidate_{c.get('candidate_id')}_not_real_verified",
                c.get("real_production_vehicle") is not True,
                "no verified real vehicle candidate exists in milestone 1")
        v.check(f"shortlist_candidate_{c.get('candidate_id')}_needs_check",
                bool(str(c.get("requires_before_acquisition") or "").strip()),
                "shortlisted candidate needs a before-acquisition check")

    # Missing coverage reports every vehicle and every missing group.
    v.require(missing.get("phase_complete") is False, "phase_not_complete")
    v.require(missing.get("missing_part_groups") == COMPONENT_GROUPS, "missing_part_groups_all_12")
    v.require(set(missing.get("vehicles_without_real_model") or []) == expected_set,
              "missing_coverage_lists_every_vehicle")
    v.require(len(missing.get("vehicles_without_real_model") or []) == len(expected),
              "missing_coverage_count_matches")
    v.require(bool(str(missing.get("gate_reason") or "").strip()), "missing_coverage_gate_reason")

    # Manifest honesty and deliverable references.
    v.require(manifest.get("phase_complete") is False, "manifest_phase_not_complete")
    v.require(manifest.get("milestone_status", "").startswith(
        ("registry_licensing_evidence_and_coverage_gaps_documented", "complete_after_validation")),
        "manifest_milestone_status", str(manifest.get("milestone_status")))
    counts = manifest.get("counts") or {}
    v.require(counts.get("real_complete_vehicles_acquired") == 0, "manifest_zero_real_acquired")
    v.require(counts.get("real_x_ray_ready_vehicles") == 0, "manifest_zero_real_xray_ready")
    v.require(counts.get("project_vehicles") == len(expected), "manifest_project_vehicle_count")
    for key, rel in (manifest.get("deliverables") or {}).items():
        v.check(f"manifest_deliverable_{key}", (ROOT / rel).is_file(), rel)
    v.require(manifest.get("validation_report") ==
              "07_TOOLS_AND_CONVERSION/Real_Vehicles/data/validation_report.json",
              "manifest_validation_report_path")

    return v, out


def main() -> int:
    v, out = validate()
    write = "--write" in sys.argv
    passed = not v.errors
    payload = {
        "schema_version": "1.0", "phase": "real_automotive_glb_master_collection", "milestone": "1",
        "generated_on": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "evidence_date": EVIDENCE_DATE, "status": "passed" if passed else "failed",
        "checks_passed": sum(1 for _, ok in v.checks if ok), "checks_total": len(v.checks),
        "errors": v.errors,
        "checks": [{"name": n, "status": "passed" if ok else "failed"} for n, ok in v.checks],
    }
    if write and (DATA / "manifest.json").is_file():
        manifest = load(DATA / "manifest.json")
        manifest["milestone_1_status"] = "complete_after_validation" if passed else "validation_failed"
        manifest["phase_complete"] = False
        manifest["validation_report"] = "07_TOOLS_AND_CONVERSION/Real_Vehicles/data/validation_report.json"
        manifest["validation_checks"] = {"passed": payload["checks_passed"], "total": payload["checks_total"]}
        (DATA / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if write:
        (DATA / "validation_report.json").write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Real vehicle registry validation {'PASSED' if passed else 'FAILED'}: "
          f"{payload['checks_passed']}/{payload['checks_total']} checks, {len(v.errors)} errors")
    for err in v.errors[:40]:
        print("ERROR: " + err)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
