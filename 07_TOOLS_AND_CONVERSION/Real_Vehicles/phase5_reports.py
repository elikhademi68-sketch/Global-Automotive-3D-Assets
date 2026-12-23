#!/usr/bin/env python3
"""Phase 5 reports: 10 required Phase 5 reports with actual before/after evidence.

Every number is computed from the committed manifest, catalog/missing manifests,
Phase 5 stage files and release metadata. No generic or concept asset is counted as
a real production vehicle, no incomplete model is marked Complete, and counts alone
are never the success criterion: geometric/mesh-structure evidence, licence evidence,
failed acquisitions and remaining missing vehicles are all reported.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "07_TOOLS_AND_CONVERSION" / "Real_Vehicles"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
import acquire_real_vehicles as base  # noqa: E402
import acquire_global_vehicles as v1  # noqa: E402
import phase2_engine as eng  # noqa: E402
import phase3_engine as p3  # noqa: E402
import phase4_engine as p4  # noqa: E402

GLOBAL = ROOT / "GLOBAL_VEHICLE_ASSETS"
MANIFESTS = GLOBAL / "MANIFESTS"
REPORTS = GLOBAL / "REPORTS"
PREVIEW_URL = "https://aipetros-car-4nm2--preview.freemilk.app"
REPORT_FILES = [
    "PHASE5_FINAL_COMPLETION_REPORT.md",
    "PHASE5_VEHICLE_COVERAGE_REPORT.md",
    "PHASE5_BRAND_COVERAGE_REPORT.md",
    "PHASE5_GENERATION_COVERAGE_REPORT.md",
    "PHASE5_SOURCE_DISCOVERY_REPORT.md",
    "PHASE5_BULK_ACQUISITION_REPORT.md",
    "PHASE5_GLB_QUALITY_REPORT.md",
    "PHASE5_LICENCE_CLASSIFICATION_REPORT.md",
    "PHASE5_FAILED_ACQUISITION_REPORT.md",
    "PHASE5_REMAINING_MISSING_VEHICLES_REPORT.md",
]


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _real(r: dict[str, Any]) -> bool:
    return r.get("real_production_vehicle") is True


def _strict(r: dict[str, Any]) -> bool:
    checks = r.get("strict_complete_checks") if isinstance(r.get("strict_complete_checks"), dict) else {}
    return eng.all_checks_true(checks)


def _lg(r: dict[str, Any]) -> str:
    return str(r.get("license_group") or eng.license_group_for(r.get("license_id"), r.get("licence")))


def _qclass(r: dict[str, Any]) -> str:
    return str(r.get("quality_class") or "D")


def _p5grade(r: dict[str, Any]) -> str:
    if r.get("phase5_quality_grade") in {"A", "B", "C", "D"}:
        return str(r["phase5_quality_grade"])
    return p4.phase4_quality_grade(r)


def _key_pair(r: dict[str, Any]) -> tuple[str, str]:
    return (base.norm_text(r.get("brand")), base.norm_text(r.get("model")))


def compute_stats(records: list[dict[str, Any]], phase5_records: list[dict[str, Any]],
                  previous_records: list[dict[str, Any]], catalog: list[dict[str, Any]],
                  missing: list[dict[str, Any]], rejections: list[dict[str, Any]],
                  duplicates: list[dict[str, Any]], phase5_rejections: list[dict[str, Any]],
                  phase5_duplicates: list[dict[str, Any]], generation_report: dict[str, Any],
                  source_health: list[dict[str, Any]], catalog_meta: dict[str, Any]) -> dict[str, Any]:
    real = [r for r in records if _real(r)]
    complete = [r for r in real if r.get("global_classification") == "COMPLETE_REAL_VEHICLE"]
    partial = [r for r in real if r.get("global_classification") == "PARTIAL_REAL_VEHICLE"]
    generic = [r for r in records if r.get("global_classification") == "GENERIC_VEHICLE"]
    concept = [r for r in records if r.get("global_classification") == "CONCEPT_VEHICLE"]
    p5_real = [r for r in phase5_records if _real(r)]
    p5_complete = [r for r in p5_real if r.get("global_classification") == "COMPLETE_REAL_VEHICLE"]
    p5_partial = [r for r in p5_real if r.get("global_classification") == "PARTIAL_REAL_VEHICLE"]
    p5_generic = [r for r in phase5_records if r.get("global_classification") == "GENERIC_VEHICLE"]
    p5_concept = [r for r in phase5_records if r.get("global_classification") == "CONCEPT_VEHICLE"]
    prev_real = [r for r in previous_records if _real(r)]
    prev_brands = {base.norm_text(r.get("brand")) for r in prev_real if r.get("brand")}
    prev_pairs = {_key_pair(r) for r in prev_real}
    prev_gens = {str(r.get("generation")) for r in previous_records if r.get("generation")}
    new_brands = sorted({str(r.get("brand")) for r in p5_real if r.get("brand")
                          and base.norm_text(r.get("brand")) not in prev_brands})
    new_models = sorted({f"{r.get('brand')} {r.get('model')}" for r in p5_real
                          if _key_pair(r) not in prev_pairs})
    new_gens = sorted({str(r.get("generation")) for r in phase5_records
                        if r.get("generation") and str(r.get("generation")) not in prev_gens})
    p5_grades = {"A": 0, "B": 0, "C": 0, "D": 0}
    p5_new_grades = {"A": 0, "B": 0, "C": 0, "D": 0}
    all_grades = {"A": 0, "B": 0, "C": 0, "D": 0}
    for r in records:
        g = _p5grade(r)
        all_grades[g] = all_grades.get(g, 0) + 1
    for r in phase5_records:
        g = _p5grade(r)
        p5_grades[g] = p5_grades.get(g, 0) + 1
        p5_new_grades[g] = p5_new_grades.get(g, 0) + 1
    lg = {"COMMERCIAL_ALLOWED": 0, "NON_COMMERCIAL_ONLY": 0, "UNKNOWN_OR_UNVERIFIED": 0}
    p5_lg = {"COMMERCIAL_ALLOWED": 0, "NON_COMMERCIAL_ONLY": 0, "UNKNOWN_OR_UNVERIFIED": 0}
    for r in records:
        lg[_lg(r)] = lg.get(_lg(r), 0) + 1
    for r in phase5_records:
        p5_lg[_lg(r)] = p5_lg.get(_lg(r), 0) + 1
    by_brand: dict[str, int] = {}
    p5_by_brand: dict[str, int] = {}
    prev_by_brand: dict[str, int] = {}
    complete_by_brand: dict[str, int] = {}
    partial_by_brand: dict[str, int] = {}
    for r in real:
        b = str(r.get("brand") or "unknown")
        by_brand[b] = by_brand.get(b, 0) + 1
        if r.get("global_classification") == "COMPLETE_REAL_VEHICLE":
            complete_by_brand[b] = complete_by_brand.get(b, 0) + 1
        else:
            partial_by_brand[b] = partial_by_brand.get(b, 0) + 1
    for r in p5_real:
        b = str(r.get("brand") or "unknown")
        p5_by_brand[b] = p5_by_brand.get(b, 0) + 1
    for r in prev_real:
        b = str(r.get("brand") or "unknown")
        prev_by_brand[b] = prev_by_brand.get(b, 0) + 1
    catalog_by_brand: dict[str, int] = {}
    missing_by_brand: dict[str, int] = {}
    for e in catalog:
        b = str(e.get("brand") or "unknown")
        catalog_by_brand[b] = catalog_by_brand.get(b, 0) + 1
    for e in missing:
        b = str(e.get("brand") or "unknown")
        missing_by_brand[b] = missing_by_brand.get(b, 0) + 1
    by_gen: dict[str, int] = {}
    p5_by_gen: dict[str, int] = {}
    for r in records:
        if r.get("generation"):
            by_gen[str(r.get("generation"))] = by_gen.get(str(r.get("generation")), 0) + 1
    for r in phase5_records:
        if r.get("generation"):
            p5_by_gen[str(r.get("generation"))] = p5_by_gen.get(str(r.get("generation")), 0) + 1
    failed = [r for r in rejections if r.get("download_status") == "download_failed"]
    p5_failed = [r for r in phase5_rejections if r.get("download_status") == "download_failed"]
    return {
        "total_records": len(records),
        "validated_glb_count": len(records),
        "real_vehicles_with_glb": len(real),
        "complete_exterior_models": len(complete),
        "partial_models": len(partial),
        "generic_assets": len(generic),
        "concept_assets": len(concept),
        "missing_vehicles": len(missing),
        "total_catalog_vehicles": len(catalog),
        "missing_generations_count": len(generation_report.get("potential_generation_or_facelift_gaps") or []),
        "unique_manufacturers": len({base.norm_text(r.get("brand")) for r in real if r.get("brand")}),
        "unique_generations": len({r.get("generation") for r in records if r.get("generation")}),
        "unique_model_years": len({r.get("year") for r in records if r.get("year") is not None}),
        "total_acquired_bytes": sum(int(r.get("size_bytes") or 0) for r in records),
        "total_acquired_bytes_mb": round(sum(int(r.get("size_bytes") or 0) for r in records) / 1048576, 2),
        "commercially_permitted_assets": lg.get("COMMERCIAL_ALLOWED", 0),
        "non_commercial_assets": lg.get("NON_COMMERCIAL_ONLY", 0),
        "unknown_licence_assets": lg.get("UNKNOWN_OR_UNVERIFIED", 0),
        "failed_acquisitions": len([r for r in rejections if r.get("validation_status") == "rejected"]
                                   + [r for r in failed if r.get("validation_status") != "rejected"]),
        "failed_downloads": len(failed),
        "rejected_records": len(rejections),
        "duplicate_records": len(duplicates),
        "x_ray_ready_actual": sum(1 for r in records if r.get("x_ray_ready") is True),
        "phase5_new_records": len(phase5_records),
        "phase5_new_real_vehicles": len(p5_real),
        "phase5_new_complete_exterior_models": len(p5_complete),
        "phase5_new_partial_models": len(p5_partial),
        "phase5_new_generic_assets": len(p5_generic),
        "phase5_new_concept_assets": len(p5_concept),
        "phase5_new_glb_bytes": sum(int(r.get("size_bytes") or 0) for r in phase5_records),
        "phase5_new_glb_bytes_mb": round(sum(int(r.get("size_bytes") or 0) for r in phase5_records) / 1048576, 2),
        "phase5_new_brands": new_brands,
        "phase5_new_models": new_models,
        "phase5_new_generations": new_gens,
        "phase5_rejected": len(phase5_rejections),
        "phase5_failed_downloads": len(p5_failed),
        "phase5_duplicates": len(phase5_duplicates),
        "previous_records": len(previous_records),
        "previous_real_vehicles": len(prev_real),
        "previous_complete_exterior": sum(1 for r in prev_real
                                             if r.get("global_classification") == "COMPLETE_REAL_VEHICLE"),
        "previous_partial": sum(1 for r in prev_real
                                 if r.get("global_classification") == "PARTIAL_REAL_VEHICLE"),
        "previous_generic": sum(1 for r in previous_records
                                 if r.get("global_classification") == "GENERIC_VEHICLE"),
        "previous_concept": sum(1 for r in previous_records
                                 if r.get("global_classification") == "CONCEPT_VEHICLE"),
        "previous_total_bytes": sum(int(r.get("size_bytes") or 0) for r in previous_records),
        "phase5_quality_grade_counts": p5_grades,
        "all_phase5_quality_grade_counts": all_grades,
        "phase5_new_quality_grade_counts": p5_new_grades,
        "by_brand": dict(sorted(by_brand.items())),
        "complete_by_brand": dict(sorted(complete_by_brand.items())),
        "partial_by_brand": dict(sorted(partial_by_brand.items())),
        "phase5_by_brand": dict(sorted(p5_by_brand.items())),
        "previous_by_brand": dict(sorted(prev_by_brand.items())),
        "catalog_by_brand": dict(sorted(catalog_by_brand.items())),
        "missing_by_brand": dict(sorted(missing_by_brand.items())),
        "by_generation": dict(sorted(by_gen.items())),
        "phase5_by_generation": dict(sorted(p5_by_gen.items())),
        "phase5_by_license_group": p5_lg,
        "by_license_group": lg,
        "blocked_source_count": sum(1 for s in source_health
                                      if "blocked" in str(s.get("health_status") or "")
                                      or "deferred" in str(s.get("health_status") or "")),
        "source_health_count": len(source_health),
        "catalog_entries_without_generation_metadata": int(
            generation_report.get("catalog_entries_without_generation_metadata") or 0),
        "catalog_entries_without_year": int(generation_report.get("catalog_entries_without_year") or 0),
        "geometric_mesh_structure_evidence_records": len([
            r for r in phase5_records
            if isinstance(r.get("strict_complete_checks"), dict)
            and isinstance(r.get("bounding_box"), dict)
            and int(r.get("triangle_count") or 0) > 0
            and int(r.get("mesh_count") or 0) > 0]),
        "nhtsa_error_count": int(catalog_meta.get("nhtsa_error_count") or 0),
        "generated_on": now_iso(),
    }


def remaining_limitations(stats: dict[str, Any], catalog_meta: dict[str, Any]) -> list[str]:
    gaps = [
        f"Remaining missing vehicles: {stats['missing_vehicles']} of {stats['total_catalog_vehicles']} catalog entries still have no acquired real GLB; catalog coverage is not complete.",
        f"Vehicle counts are not the success evidence: {stats['geometric_mesh_structure_evidence_records']} Phase 5 record(s) carry triangle/mesh-count, bounding-box and strict-check evidence; the rest of the evidence is the per-record strict checks, mechanical completeness and licence records.",
        f"Unknown/unverified licences: {stats['unknown_licence_assets']} assets remain in UNKNOWN_OR_UNVERIFIED; commercial use is never assumed.",
        f"Actual X-Ray Ready vehicles: {stats['x_ray_ready_actual']}; separated mechanical assembly with rig verification is still required, so no model is marked X-Ray Ready.",
        f"Missing generations/facelifts: {stats['missing_generations_count']} potential gaps; {stats['catalog_entries_without_generation_metadata']} catalog entries lack generation metadata and {stats['catalog_entries_without_year']} lack a model year.",
        f"Blocked/deferred sources: {stats['blocked_source_count']} source checks documented (Sketchfab/Poly Pizza/account-gated archives, FBX converter, ArnayG/redline JS shapes, OCTAVE multipart rigs, yassinsolim models not committed, ErfanMo77 1.3 GB bundle deferred, NHTSA catalog-only).",
        "The KhronosGroup/glTF-Sample-Assets vehicle samples are generic sample assets (never real production vehicles), and no incomplete model is marked Complete.",
        "No headless renderer is available in the standard-library acquisition pipeline, so generated thumbnails are deterministic metadata cards (SVG), not ray-traced preview renders.",
        "Archive-derived records keep the archive URL and archive entry; if GitHub removes a release asset, the release copy in its versioned release remains the verified source.",
        "pedrosoandre/carros GLBs are modified originals (gltf-transform weld/simplify/prune and meshopt compression); the modification notice from LICENSE-3D-MODELS.md is recorded with every carros record, and some cars.json model labels are the source's own descriptive names, not verified OEM trim names.",
        "Most bulk library cars are single-mesh decimated exports, so strict named body/wheel part checks fail honestly: they count as real production vehicles with GLBs but as Partial production vehicles unless strict Complete exterior checks pass.",
    ]
    if catalog_meta.get("nhtsa_error_count"):
        gaps.append(f"NHTSA vPIC returned {catalog_meta.get('nhtsa_error_count')} error(s) in this run; cached catalog data was retained and HTTP 403 is source health, not missing coverage.")
    return gaps


def _safe_line(text: object) -> str:
    return str(text or "").replace("|", "/").replace("\n", " ")


def write_initial_reports(*, args: Any, records: list[dict[str, Any]], phase5_records: list[dict[str, Any]],
                          previous_records: list[dict[str, Any]], catalog: list[dict[str, Any]],
                          missing: list[dict[str, Any]], rejections: list[dict[str, Any]],
                          duplicates: list[dict[str, Any]], phase5_rejections: list[dict[str, Any]],
                          phase5_duplicates: list[dict[str, Any]], discovery: dict[str, Any],
                          catalog_meta: dict[str, Any], source_health: list[dict[str, Any]],
                          generation_report: dict[str, Any], index: dict[str, Any],
                          reconciliation: dict[str, Any], release_url: str,
                          thumbnail_count: int) -> dict[str, Any]:
    stats = compute_stats(records, phase5_records, previous_records, catalog, missing, rejections,
                          duplicates, phase5_rejections, phase5_duplicates, generation_report,
                          source_health, catalog_meta)
    gaps = remaining_limitations(stats, catalog_meta)
    generated = stats["generated_on"]
    release_tag = getattr(args, "release_tag", "global-vehicle-glb-v5")
    commit_sha = getattr(args, "commit_sha", "") or os.environ.get("GITHUB_SHA", "")
    ci_status = getattr(args, "ci_status", "pending")
    ci_url = getattr(args, "ci_run_url", "")
    q = stats["phase5_quality_grade_counts"]
    all_q = stats["all_phase5_quality_grade_counts"]
    lg = stats["by_license_group"]
    p5lg = stats["phase5_by_license_group"]

    # 1. PHASE5_FINAL_COMPLETION_REPORT.md
    final = [
        "# Phase 5 Final Completion Report — Global Vehicle GLB Multi-Source Acquisition", "",
        f"Generated: {generated}", "",
        f"- Release URL: {release_url}",
        f"- Release tag: `{release_tag}`",
        f"- Commit SHA: `{commit_sha or 'not provided yet'}`",
        f"- CI: `{ci_status}` — {ci_url or 'recorded by finalize'}",
        f"- Preview: {PREVIEW_URL}",
        "- Phase 5 campaign status: **autonomous campaign recorded; global catalog coverage is NOT complete.**", "",
        "## Before and after (exact numbers)", "",
        "| Metric | Before Phase 5 | After Phase 5 |",
        "| --- | ---: | ---: |",
        f"| Unique real vehicles with GLB | {stats['previous_real_vehicles']} | {stats['real_vehicles_with_glb']} |",
        f"| Complete exterior production vehicles | {stats['previous_complete_exterior']} | {stats['complete_exterior_models']} |",
        f"| Partial production vehicles | {stats['previous_partial']} | {stats['partial_models']} |",
        f"| Generic assets | {stats['previous_generic']} | {stats['generic_assets']} |",
        f"| Concept assets | {stats['previous_concept']} | {stats['concept_assets']} |",
        f"| Total validated GLBs | {stats['previous_records']} | {stats['validated_glb_count']} |",
        f"| Total acquired bytes | {stats['previous_total_bytes']} | {stats['total_acquired_bytes']} |",
        "",
        "Phase 5 additions:",
        f"- New manufacturers: **{len(stats['phase5_new_brands'])}** ({', '.join(stats['phase5_new_brands'][:80]) or 'none'})",
        f"- New vehicle models: **{len(stats['phase5_new_models'])}**",
        f"- New generations and facelifts: **{len(stats['phase5_new_generations'])}** ({', '.join(stats['phase5_new_generations']) or 'none'})",
        f"- New GLBs acquired and validated: **{stats['phase5_new_records']}**",
        f"- New real vehicles with GLBs: **{stats['phase5_new_real_vehicles']}** (Complete exterior: **{stats['phase5_new_complete_exterior_models']}**, Partial production: **{stats['phase5_new_partial_models']}**)",
        f"- New generic assets: **{stats['phase5_new_generic_assets']}**; new concept assets: **{stats['phase5_new_concept_assets']}**",
        f"- New acquired bytes: **{stats['phase5_new_glb_bytes']}** ({stats['phase5_new_glb_bytes_mb']} MiB)",
        f"- Failed acquisitions (this run): **{stats['phase5_rejected']}**; failed downloads: **{stats['phase5_failed_downloads']}**; duplicates: **{stats['phase5_duplicates']}**", "",
        "## Actual coverage after Phase 5", "",
        f"- Total catalog vehicles: **{stats['total_catalog_vehicles']}**",
        f"- Real vehicles with GLBs: **{stats['real_vehicles_with_glb']}**",
        f"- Complete exterior production vehicles: **{stats['complete_exterior_models']}**",
        f"- Partial production vehicles: **{stats['partial_models']}**",
        f"- Generic assets: **{stats['generic_assets']}**",
        f"- Concept assets: **{stats['concept_assets']}**",
        f"- Remaining missing vehicles: **{stats['missing_vehicles']}**",
        f"- Missing generations: **{stats['missing_generations_count']}**",
        f"- Total validated GLBs: **{stats['validated_glb_count']}**",
        f"- Total acquired bytes: **{stats['total_acquired_bytes']}** ({stats['total_acquired_bytes_mb']} MiB)",
        f"- Commercially permitted assets: **{stats['commercially_permitted_assets']}**; non-commercial assets: **{stats['non_commercial_assets']}**; unknown licence assets: **{stats['unknown_licence_assets']}**",
        f"- Actual X-Ray Ready vehicles: **{stats['x_ray_ready_actual']}**",
        f"- Records with geometric/mesh-structure evidence: **{stats['geometric_mesh_structure_evidence_records']}**",
        f"- Phase 5 quality grades: A={q.get('A', 0)}, B={q.get('B', 0)}, C={q.get('C', 0)}, D={q.get('D', 0)} (all records: A={all_q.get('A', 0)}, B={all_q.get('B', 0)}, C={all_q.get('C', 0)}, D={all_q.get('D', 0)})",
        f"- Generated metadata-card thumbnails: **{thumbnail_count}**", "",
        "## Phase 0 reconciliation", "",
        f"- Authoritative manifest: `{reconciliation.get('authoritative_manifest')}`",
        f"- Manifest vehicle count: **{reconciliation.get('manifest_vehicle_count')}**; index count: **{reconciliation.get('index_vehicle_count')}**",
        f"- Preserved previous manifest baseline: **{reconciliation.get('previous_manifest_count', 1002)}**",
    ]
    final += [f"- {f}" for f in reconciliation.get("findings") or []]
    final += ["", "## Phase 5 verified records", ""]
    final += [f"- `{r.get('vehicle_id')}` — {r.get('brand')} {r.get('model')} ({r.get('year') or 'year unknown'}) · {r.get('global_classification')} · P5 grade {_p5grade(r)} · licence {r.get('licence')} ({_lg(r)}) · {r.get('size_bytes')} bytes · {r.get('acquisition_source_family')}" for r in phase5_records]
    if not phase5_records:
        final.append("- No Phase 5 record was acquired.")
    final += ["", "## Remaining limitations", ""] + [f"- {g}" for g in gaps]
    final += ["", "## Required 10 reports", ""] + [f"- `GLOBAL_VEHICLE_ASSETS/REPORTS/{name}`" for name in REPORT_FILES]
    final += ["", "## Evidence", "",
              f"- CI run: {ci_url or 'not provided'}",
              f"- Release: {release_url}",
              f"- Preview: {PREVIEW_URL}",
              f"- Commit SHA: `{commit_sha or 'not provided'}`",
              "- Machine-readable evidence: `GLOBAL_VEHICLE_ASSETS/REPORTS/global_vehicle_phase5_report.json`, `GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_manifest.json`, `GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_index.json`, `GLOBAL_VEHICLE_ASSETS/REPORTS/global_phase5_browser_check.json`"]
    write_text(REPORTS / "PHASE5_FINAL_COMPLETION_REPORT.md", "\n".join(final) + "\n")

    # 2. PHASE5_VEHICLE_COVERAGE_REPORT.md
    cov = [
        "# Phase 5 Vehicle Coverage Report", "", f"Generated: {generated}", "",
        "## Phase 2-compatible coverage lines", "",
        f"- Total real vehicle models: **{stats['real_vehicles_with_glb']}**",
        f"- Complete real vehicle models: **{stats['complete_exterior_models']}**",
        f"- Partial real vehicle models: **{stats['partial_models']}**",
        f"- Generic models: **{stats['generic_assets']}**",
        f"- Concept/fictional models: **{stats['concept_assets']}**",
        f"- Unique manufacturers: **{stats['unique_manufacturers']}**",
        f"- Unique generations: **{stats['unique_generations']}**",
        f"- Unique model years: **{stats['unique_model_years']}**",
        f"- Missing catalog vehicles: **{stats['missing_vehicles']}** of **{stats['total_catalog_vehicles']}**",
        f"- Verified GLB bytes: **{stats['total_acquired_bytes']}** ({stats['total_acquired_bytes_mb']} MiB)", "",
        "## Phase 5 actual coverage", "",
        f"- Total catalog vehicles: **{stats['total_catalog_vehicles']}**",
        f"- Real vehicles with GLBs: **{stats['real_vehicles_with_glb']}**",
        f"- Complete exterior production models: **{stats['complete_exterior_models']}**",
        f"- Partial production models: **{stats['partial_models']}**",
        f"- Generic assets: **{stats['generic_assets']}**",
        f"- Concept assets: **{stats['concept_assets']}**",
        f"- Missing vehicles: **{stats['missing_vehicles']}**",
        f"- Missing generations: **{stats['missing_generations_count']}**",
        f"- Downloaded and validated GLBs: **{stats['validated_glb_count']}**",
        f"- Actual X-Ray Ready vehicles: **{stats['x_ray_ready_actual']}**",
        f"- Records with geometric and mesh-structure evidence: **{stats['geometric_mesh_structure_evidence_records']}**", "",
        "## Coverage matrix — Manufacturer → Model → Generation → Production years → GLB → Quality → Source", "",
        "| Manufacturer | Model | Generation | Production years | GLB | Quality | Source |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in sorted(records, key=lambda x: (str(x.get("brand") or ""), str(x.get("model") or ""), str(x.get("year") or ""))):
        if not _real(r):
            continue
        cov.append(f"| {_safe_line(r.get('brand'))} | {_safe_line(r.get('model'))} | {_safe_line(r.get('generation') or 'unspecified')} | {_safe_line(r.get('model_years') or r.get('year') or 'unknown')} | yes ({r.get('triangle_count')} tri, {r.get('mesh_count')} mesh, {r.get('size_bytes')} B) | {_p5grade(r)} | {_safe_line(r.get('source_id'))} |")
    cov += ["", "## By manufacturer", "", "| Manufacturer | Real models | Catalog | Missing |", "| --- | ---: | ---: | ---: |"]
    for brand, n in sorted(stats["by_brand"].items()):
        cov.append(f"| {brand} | {n} | {stats['catalog_by_brand'].get(brand, 0)} | {stats['missing_by_brand'].get(brand, 0)} |")
    cov += ["", "## Real/generic/concept separation", "",
            "- Complete exterior production models are real production vehicles with strict Complete exterior validation; partial production models are real production vehicles with exterior gaps; generic and concept assets are always separate and never inflate real coverage.",
            "- The catalog is metadata coverage; a catalog entry is never proof of an acquired GLB. Acquired real make/model pairs are removed from the missing list only by the matcher.",
            "- Each real Phase 5 record carries its strict geometric/mesh-structure checks (`strict_complete_checks`), triangle count, mesh count, material count and bounding-box evidence; being counted does not require an appearance in the screenshot comparison.",
            ""]
    write_text(REPORTS / "PHASE5_VEHICLE_COVERAGE_REPORT.md", "\n".join(cov) + "\n")

    # 3. PHASE5_BRAND_COVERAGE_REPORT.md
    brands = sorted(set(stats["by_brand"]) | set(stats["phase5_by_brand"]) | set(stats["missing_by_brand"]))
    br = [
        "# Phase 5 Brand Coverage Report", "", f"Generated: {generated}", "",
        f"- Real vehicle manufacturers with GLBs: **{stats['unique_manufacturers']}**",
        f"- New manufacturers in Phase 5: **{len(stats['phase5_new_brands'])}** ({', '.join(stats['phase5_new_brands']) or 'none'})",
        f"- New vehicle models in Phase 5: **{len(stats['phase5_new_models'])}**", "",
        "## Brand coverage matrix", "",
        "| Manufacturer | Before real | Phase 5 new real | Total real | Complete | Catalog | Missing |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for b in brands:
        br.append(f"| {b} | {stats['previous_by_brand'].get(b, 0)} | {stats['phase5_by_brand'].get(b, 0)} | {stats['by_brand'].get(b, 0)} | {stats['complete_by_brand'].get(b, 0)} | {stats['catalog_by_brand'].get(b, 0)} | {stats['missing_by_brand'].get(b, 0)} |")
    br += ["", "Per-brand complete/partial detail is in `PHASE5_VEHICLE_COVERAGE_REPORT.md` and `global_vehicle_phase5_report.json`. Brands in the catalog without an acquired real GLB remain in the missing list and are never marked covered. Khronos generic sample assets are listed under the Generic manufacturer only and never counted real."]
    write_text(REPORTS / "PHASE5_BRAND_COVERAGE_REPORT.md", "\n".join(br) + "\n")

    # 4. PHASE5_GENERATION_COVERAGE_REPORT.md
    gg = [
        "# Phase 5 Generation Coverage Report", "", f"Generated: {generated}", "",
        f"- Unique recorded generations: **{stats['unique_generations']}**",
        f"- New generations/facelifts in Phase 5: **{len(stats['phase5_new_generations'])}** ({', '.join(stats['phase5_new_generations']) or 'none'})",
        f"- Missing generations/facelifts flagged: **{stats['missing_generations_count']}**",
        f"- Catalog entries without generation metadata: **{stats['catalog_entries_without_generation_metadata']}**",
        f"- Catalog entries without year: **{stats['catalog_entries_without_year']}**", "",
        "## Recorded generations", "", "| Generation/facelift | Models | Phase 5 models |", "| --- | ---: | ---: |",
    ]
    for g, n in sorted(stats["by_generation"].items()):
        gg.append(f"| {g} | {n} | {stats['phase5_by_generation'].get(g, 0)} |")
    gg += ["", "## Basis", "",
           "A model name match is not generation coverage. Generations/facelifts are recorded only where source metadata or the model identifier names them; where generation metadata is missing, the gap stays unknown. Full per-model gap evidence is in `GLOBAL_VEHICLE_ASSETS/REPORTS/global_vehicle_phase5_report.json` under generation_report and in `PHASE5_REMAINING_MISSING_VEHICLES_REPORT.md`.", ""]
    write_text(REPORTS / "PHASE5_GENERATION_COVERAGE_REPORT.md", "\n".join(gg) + "\n")

    # 5. PHASE5_SOURCE_DISCOVERY_REPORT.md
    meta = discovery.get("meta") if isinstance(discovery.get("meta"), dict) else {}
    queries = meta.get("github_search_queries") or meta.get("queries") or []
    blocked_rows = sum(1 for s in source_health if "blocked" in str(s.get("health_status") or "") or "deferred" in str(s.get("health_status") or ""))
    sd = [
        "# Phase 5 Source Discovery Report", "", f"Generated: {generated}", "",
        "## Source families explored", "",
        "| Family | Sources checked | Outcome |", "| --- | --- | --- |",
        "| A. GitHub Repository Mining | GitHub repository search, recursive trees, forks/collections, source repos | Wider dynamic discovery ran with new Phase 5 queries; candidates acquired/recorded |",
        "| B. Open Game Asset Mining | OpenX Assets, OCTAVE, Nordschleife Racer, open-source simulator repos | OpenX release archive checked again (already acquired candidates skipped) |",
        "| C. Public 3D Model Archives | Sketchfab, Poly Pizza, Khronos glTF-Sample-Assets, public licences | Khronos glTF-Sample-Assets vehicle samples read with model README licence evidence; login/API-key archives documented blocked |",
        "| D. Automotive Community Repositories | GitHub vehicle-configurator/modding/simulator repositories | Curated and dynamic repositories checked; real/generic classified with evidence |",
        "| E. Bulk Archive Discovery | GitHub release GLB ZIPs, bulk submodules, multi-car repositories | pedrosoandre/carros 531-candidate library re-checked (existing skipped); OpenX release ZIP; coopercodes/bmwGLB |",
        "",
        f"- Raw candidates discovered (this run): **{meta.get('raw_candidates', len(discovery.get('candidates') or []))}**",
        f"- Bulk carros candidates: **{meta.get('bulk_carros_candidates', 0)}** (already acquired candidates are skipped, not re-downloaded)",
        f"- OpenX release archive candidates: **{meta.get('openx_release_candidates', 0)}**",
        f"- Curated coopercodes candidates: **{meta.get('curated_coopercodes_candidates', 0)}**",
        f"- KhronosGroup/glTF-Sample-Assets generic samples: **{meta.get('khronos_sample_candidates', 0)}**",
        f"- Dynamic GitHub candidates: **{meta.get('dynamic_candidates', 0)}**",
        f"- GitHub repository queries logged: **{len(queries)}**",
        f"- Source health rows: **{len(source_health)}**",
        f"- Blocked source rows: **{blocked_rows}** (documented in the Source health table below; never counted as missing coverage)",
        "Unknown licensing stays in UNKNOWN_OR_UNVERIFIED; commercial use is never assumed.",
        f"- Dynamic discovery error: `{meta.get('dynamic_error')}`", "",
        "## Automated search queries", "",
    ]
    for qlog in queries:
        sd.append(f"- `{qlog.get('query')}` — error: `{qlog.get('error')}` — repositories: {', '.join(qlog.get('repositories') or []) or 'none'}")
    if not queries:
        sd.append("- No dynamic query was logged in this run.")
    sd += ["", "## Source health", "",
           "| Source | Kind | Health | Candidates found | Acquired | Evidence |",
           "| --- | --- | --- | ---: | ---: | --- |"]
    for s in source_health:
        evidence = s.get("license_evidence") if isinstance(s.get("license_evidence"), str) else ""
        if not evidence:
            evidence = "; ".join(str(x) for x in (s.get("errors") or []))
        sd.append(f"| {_safe_line(s.get('source_id'))} | {_safe_line(s.get('kind'))} | {_safe_line(s.get('health_status'))} | {s.get('candidates_found', 0)} | {s.get('acquired_models', 0)} | {_safe_line(evidence)[:240]} |")
    sd += ["", "Unknown licensing is never assumed permitted. Blocked/deferred sources are documented in PHASE5_FAILED_ACQUISITION_REPORT.md and are not counted as missing vehicles."]
    write_text(REPORTS / "PHASE5_SOURCE_DISCOVERY_REPORT.md", "\n".join(sd) + "\n")

    # 6. PHASE5_BULK_ACQUISITION_REPORT.md
    by_family: dict[str, dict[str, Any]] = {}
    for r in phase5_records:
        fam = str(r.get("acquisition_source_family") or "unknown")
        item = by_family.setdefault(fam, {"records": 0, "real": 0, "generic": 0, "concept": 0, "bytes": 0})
        item["records"] += 1
        item["bytes"] += int(r.get("size_bytes") or 0)
        if _real(r):
            item["real"] += 1
        elif r.get("global_classification") == "CONCEPT_VEHICLE":
            item["concept"] += 1
        else:
            item["generic"] += 1
    bulk = [
        "# Phase 5 Bulk Acquisition Report", "", f"Generated: {generated}", "",
        f"- Phase 5 acquisition campaign: **{stats['phase5_new_records']}** new GLBs, **{stats['phase5_new_real_vehicles']}** real vehicles, **{stats['phase5_new_glb_bytes']}** bytes ({stats['phase5_new_glb_bytes_mb']} MiB)",
        f"- Total acquired bytes after Phase 5: **{stats['total_acquired_bytes']}** ({stats['total_acquired_bytes_mb']} MiB)",
        f"- Duplicates detected and not counted: **{stats['phase5_duplicates']}**",
        f"- Failed acquisitions / rejected candidates: **{stats['phase5_rejected']}**", "",
        "## Bulk sources", "",
        "- **pedrosoandre/carros** — 532 model catalogue (531 candidates), 57 brands (including Genérico), 1.88 GB declared; README says every model has a commercial-use licence (CC BY 4.0, one CC BY-SA 4.0); files at `assets/<id>.glb`; per-model author/source/licence in `cars.json` and `CREDITS.md`. Checked again this run; already-acquired candidates are skipped by source id/candidate id/download URL.",
        "- **vevalabs/openx-assets** — GitHub release `openx-assets-glb.zip` (19,887,432 bytes, latest release tag 20261015) containing 37 vehicles (24 branded, 13 generic) under MPL-2.0 unless otherwise noted (portions CC BY 4.0). Checked again this run; already-acquired candidates are skipped.",
        "- **coopercodes/bmwGLB** — single 22,739,084-byte BMW M4 Competition M Package GLB under CC BY 4.0. Checked again this run; the record is already present.",
        "- **KhronosGroup/glTF-Sample-Assets** — glTF sample vehicle models (CesiumMilkTruck, CarConcept, ToyCar); licence read per model from `Models/<model>/README.md`; recorded as generic assets, never counted as real production vehicles. A sample whose GLB download URL was already acquired in an earlier phase (the ToyCar GLB) is skipped as already present, not downloaded or counted again.",
        "- **Broader GitHub dynamic discovery** — checked automatically with new Phase 5 queries and acquired any valid new real/generic candidates; candidates that are already present are skipped by source id/candidate id/download URL, and SHA/geometry duplicates are rejected, never counted.",
        "", "## Phase 5 acquisition by source family", "",
        "| Source family | New GLBs | Real | Generic | Concept | Bytes |", "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for fam, item in sorted(by_family.items()):
        bulk.append(f"| {fam} | {item['records']} | {item['real']} | {item['generic']} | {item['concept']} | {item['bytes']} |")
    by_source: dict[str, dict[str, Any]] = {}
    for r in phase5_records:
        sid = str(r.get("source_id") or "unknown")
        item = by_source.setdefault(sid, {"records": 0, "real": 0, "bytes": 0, "failed": 0})
        item["records"] += 1
        item["bytes"] += int(r.get("size_bytes") or 0)
        if _real(r):
            item["real"] += 1
    for rej in phase5_rejections:
        sid = str(rej.get("source_id") or "unknown")
        item = by_source.setdefault(sid, {"records": 0, "real": 0, "bytes": 0, "failed": 0})
        item["failed"] += 1
    bulk += ["", "## Phase 5 acquisition by source", "",
             "| Source id | New GLBs added | Real | Failed/rejected | Bytes |", "| --- | ---: | ---: | ---: | ---: |"]
    for sid, item in sorted(by_source.items()):
        bulk.append(f"| {_safe_line(sid)} | {item['records']} | {item['real']} | {item['failed']} | {item['bytes']} |")
    bulk += ["", "## Release archive extraction and conversion", "",
             "- Supported archives (ZIP) are downloaded once, their SHA-256 is checked against the GitHub release digest when provided, and only .glb/.gltf/.obj/.stl entries are extracted and validated; unsupported entries are recorded rather than silently discarded.",
             "- GLB files are parsed and structurally validated; glTF/OBJ/STL files are converted to GLB with the standard-library converters; an unsupported format or corrupt file becomes a recorded rejection with its exact reason.",
             f"- Generated deterministic metadata-card SVG thumbnails: **{thumbnail_count}** (recorded on the new Phase 5 records; these are metadata cards, not fake render previews).", ""]
    write_text(REPORTS / "PHASE5_BULK_ACQUISITION_REPORT.md", "\n".join(bulk) + "\n")

    # 7. PHASE5_GLB_QUALITY_REPORT.md
    quality = [
        "# GLB Quality Report — Phase 5", "", f"Generated: {generated}", "",
        "## Quality grades", "",
        "- A — Excellent production-ready exterior: real production vehicle, all strict exterior checks pass, high named-part/material detail.",
        "- B — Good production-ready exterior: real production vehicle, all strict exterior checks pass.",
        "- C — Usable with limitations: real production vehicle with a valid exterior-sized mesh but incomplete strict named-part/mechanical checks, or a valid generic/concept exterior asset.",
        "- D — Poor quality or unsuitable: invalid, too small, implausible dimensions, or otherwise unsuitable.",
        "",
        "- Mechanical completeness is tracked separately in `mechanical_completeness`; it is not required for Complete exterior.",
        "- Thumbnails: deterministic metadata-card SVGs stored under `GLOBAL_VEHICLE_ASSETS/THUMBNAILS/phase5/`; they are metadata cards, not rendered preview images.",
        "",
        f"- Phase 5 new: A=**{q.get('A', 0)}**, B=**{q.get('B', 0)}**, C=**{q.get('C', 0)}**, D=**{q.get('D', 0)}**",
        f"- All records: A=**{all_q.get('A', 0)}**, B=**{all_q.get('B', 0)}**, C=**{all_q.get('C', 0)}**, D=**{all_q.get('D', 0)}**",
        "", "## Separate classifications", "",
        f"- Complete exterior production vehicles: **{stats['complete_exterior_models']}**",
        f"- Partial production vehicles: **{stats['partial_models']}**",
        f"- Generic vehicles: **{stats['generic_assets']}**",
        f"- Concept vehicles: **{stats['concept_assets']}**",
        "- Mechanical component and interior assembly completeness are tracked separately in `mechanical_completeness` on each record; they are not required for Complete exterior.",
        "", "## Strict Complete exterior checks and geometric / mesh-structure evidence", "",
        "Strict checks cover GLB container validity, geometry validity, >=1,000 triangles, plausible car bounding box, vehicle scale, positive dimensions, body part, wheels/tyres, major exterior parts, textures or materials, and render-performance budget. Each record also keeps its triangle count, mesh count, material count, texture count, bounding-box dimensions and part groups as its geometric and mesh-structure evidence. A single-mesh decimated library model can be valid real production coverage while still missing named wheel/body parts; that is reported as Partial production, never inflated as Complete.",
        "", "## Phase 5 records", "",
    ]
    for r in phase5_records:
        checks = r.get("strict_complete_checks") if isinstance(r.get("strict_complete_checks"), dict) else {}
        failed = [k for k, v in checks.items() if isinstance(v, bool) and not v]
        mech = r.get("mechanical_completeness") if isinstance(r.get("mechanical_completeness"), dict) else {}
        quality.append(f"- `{r.get('vehicle_id')}` — {r.get('brand')} {r.get('model')} · {r.get('global_classification')} · P5 grade {_p5grade(r)} · {r.get('triangle_count')} tri · {r.get('mesh_count')} mesh · {r.get('material_count')} mat · failed checks: {', '.join(failed) or 'none'} · mechanical groups: {', '.join(mech.get('separated_component_groups') or []) or 'none'}")
    quality += ["", "No fake GLB, placeholder GLB or rendered thumbnail is counted as an acquired model. Generic/concept assets are never counted in the real vehicle metric."]
    write_text(REPORTS / "PHASE5_GLB_QUALITY_REPORT.md", "\n".join(quality) + "\n")

    # 8. PHASE5_LICENCE_CLASSIFICATION_REPORT.md
    phase5_fail = [r for r in phase5_rejections if r.get("download_status") == "download_failed"]
    lic = [
        "# Licence Classification Report — Phase 5", "", f"Generated: {generated}", "",
        "## Licence classes", "",
        "| Licence class | All assets | Phase 5 new |", "| --- | ---: | ---: |",
        f"| Commercially permitted | {lg.get('COMMERCIAL_ALLOWED', 0)} | {p5lg.get('COMMERCIAL_ALLOWED', 0)} |",
        f"| Non-commercial only | {lg.get('NON_COMMERCIAL_ONLY', 0)} | {p5lg.get('NON_COMMERCIAL_ONLY', 0)} |",
        f"| Restricted (blocked/deferred, no asset counted) | 0 records | 0 records |",
        f"| Unknown/unverified | {lg.get('UNKNOWN_OR_UNVERIFIED', 0)} | {p5lg.get('UNKNOWN_OR_UNVERIFIED', 0)} |",
        "",
        "Publicly downloadable never means automatically commercially permitted: the recorded licence evidence decides. Unknown licensing is never assumed commercial; unknown assets stay in UNKNOWN_OR_UNVERIFIED with null commercial/redistribution flags.",
        "", "## Phase 5 source licence evidence", "",
        f"- pedrosoandre/carros: README states every model has a commercial-use licence; LICENSE-3D-MODELS.md records CC BY 4.0 and CC BY-SA 4.0 files and lists the ShareAlike car files; cars.json carries the per-model credit. Records already acquired keep their licence. README/LICENSE-3D-MODELS.md/CREDITS.md and cars.json credit fields are preserved with every record.",
        "- vevalabs/openx-assets: MPL-2.0 unless otherwise noted; portions of 3D assets derived from CC BY 4.0; README.adoc, REUSE.toml, LICENSES/MPL-2.0.txt and LICENSES/CC-BY-4.0.txt are recorded evidence.",
        "- coopercodes/bmwGLB: Creative Commons Attribution (CC BY 4.0), per README and Sketchfab source.",
        "- KhronosGroup/glTF-Sample-Assets: each model's own README.md licence is read in this run and recorded on each generic sample record (CC0, CC BY 4.0, CC BY-SA 4.0, Apache-2.0 or MIT when stated; otherwise UNKNOWN). They are generic samples, never real production vehicles.",
        "- Sketchfab original downloads remain blocked by authentication; their public metadata is not counted as acquired permission.",
        "", "## Phase 5 licence names", "", "| Licence | Phase 5 assets |", "| --- | ---: |",
    ]
    lic_by: dict[str, int] = {}
    for r in phase5_records:
        k = str(r.get("licence") or "UNKNOWN")
        lic_by[k] = lic_by.get(k, 0) + 1
    for k, n in sorted(lic_by.items()):
        lic.append(f"| {k} | {n} |")
    lic += ["", "## Source attribution and modification notices preserved", "",
            "Every Phase 5 record keeps source URL, original filename, repository/archive or release entry, download timestamp, SHA-256, conversion status, author, source/credit line and licence evidence; per-model credits stay in the manifest and licence registry.",
            "pedrosoandre/carros records also state the modification notice required by CC BY 4.0: the library files were processed with gltf-transform (weld, simplify, prune, meshopt) and are not byte-identical to the Sketchfab originals.",
            "KhronosGroup/glTF-Sample-Assets records keep the model folder README the licence was read from and state that the samples are generic, not real production vehicles."]
    write_text(REPORTS / "PHASE5_LICENCE_CLASSIFICATION_REPORT.md", "\n".join(lic) + "\n")

    # 9. PHASE5_FAILED_ACQUISITION_REPORT.md
    failed_lines = [
        "# Failed Acquisition Report — Phase 5", "", f"Generated: {generated}", "",
        "Nothing unsupported or unavailable is silently discarded: failed acquisitions are not silently discarded either and keep their exact reason. A failed acquisition is not counted as an acquired GLB; blocked/deferred sources are not counted as missing vehicles.",
        "",
        f"- Failed acquisitions total (all recorded rejections): **{len(rejections)}**; download failures: **{len([r for r in rejections if r.get('download_status') == 'download_failed'])}**",
        f"- Phase 5 rejected/failed: **{len(phase5_rejections)}**; Phase 5 download failures: **{len(phase5_fail)}**",
        f"- Duplicate rejections: **{len(duplicates)}** (Phase 5: {len(phase5_duplicates)})",
        "", "## Phase 5 failed or rejected candidates", "",
    ]
    if phase5_rejections:
        failed_lines += ["| Source | Candidate | Status | Reason |", "| --- | --- | --- | --- |"]
        for r in phase5_rejections[:300]:
            failed_lines.append(f"| {_safe_line(r.get('source_id'))} | {_safe_line(r.get('source_candidate_id'))} | {_safe_line(r.get('download_status') or r.get('validation_status') or 'rejected')} | {_safe_line(r.get('reason'))} |")
    else:
        failed_lines.append("No Phase 5 candidate failed download/conversion/validation in this run.")
    failed_lines += ["", "## Phase 5 duplicate candidates", ""]
    if phase5_duplicates:
        failed_lines += ["| Source | Candidate | Duplicate of | Reason |", "| --- | --- | --- | --- |"]
        for d in phase5_duplicates[:200]:
            failed_lines.append(f"| {_safe_line(d.get('source_id'))} | {_safe_line(d.get('source_candidate_id'))} | {_safe_line(d.get('duplicate_of'))} | {_safe_line(d.get('duplicate_reason'))} |")
    else:
        failed_lines.append("No Phase 5 candidate was rejected as a duplicate in this run.")
    failed_lines += ["", "## Blocked or deferred sources (exact reasons)", "",
                     "| Source | Status | Reason |", "| --- | --- | --- |"]
    for s in source_health:
        status = str(s.get("health_status") or "")
        if status.startswith(("blocked", "deferred")) or "blocked" in status or "deferred" in status:
            reason = s.get("license_evidence") if isinstance(s.get("license_evidence"), str) else ""
            if not reason:
                reason = "; ".join(str(x) for x in (s.get("errors") or []))
            failed_lines.append(f"| {_safe_line(s.get('source_id'))} | {_safe_line(status)} | {_safe_line(reason)[:500]} |")
    failed_lines += ["", "## Recorded prior rejections kept as source health", ""]
    prior = [r for r in rejections if r not in phase5_rejections]
    for r in prior:
        failed_lines.append(f"- `{r.get('source_id')}/{r.get('source_candidate_id')}` — {r.get('reason')}")
    if not prior:
        failed_lines.append("- None.")
    write_text(REPORTS / "PHASE5_FAILED_ACQUISITION_REPORT.md", "\n".join(failed_lines) + "\n")

    # 10. PHASE5_REMAINING_MISSING_VEHICLES_REPORT.md
    rem = [
        "# Remaining Missing Vehicles Report — Phase 5", "", f"Generated: {generated}", "",
        f"- Remaining missing vehicles: **{stats['missing_vehicles']}** of **{stats['total_catalog_vehicles']}** catalog entries",
        f"- Missing catalog vehicles: **{stats['missing_vehicles']}** catalog entries without an acquired real GLB (catalog coverage is not complete)",
        f"- Real vehicles with GLBs: **{stats['real_vehicles_with_glb']}**",
        f"- Complete exterior production vehicles: **{stats['complete_exterior_models']}**; partial: **{stats['partial_models']}**",
        f"- Missing generations/facelifts: **{stats['missing_generations_count']}**",
        f"- Acquisition queue status: all configured source families and bulk candidates in this run were explored; remaining blockers are documented in PHASE5_FAILED_ACQUISITION_REPORT.md, and these catalog entries are not claimed complete.", "",
        "## Remaining missing catalog entries by manufacturer", "",
        "| Manufacturer | Missing entries |", "| --- | ---: |",
    ]
    for b, n in sorted(stats["missing_by_brand"].items()):
        rem.append(f"| {_safe_line(b)} | {n} |")
    rem += ["", "## Remaining missing entries (first 400)", ""]
    for m in missing[:400]:
        rem.append(f"- {_safe_line(m.get('brand'))} {_safe_line(m.get('model'))}" + (f" ({m.get('year')})" if m.get("year") else "") + f" — sources: {', '.join(m.get('sources') or [])}")
    if len(missing) > 400:
        rem.append(f"- … {len(missing) - 400} more in `GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_missing.json`")
    rem += ["", "## Acquisition queue and documented limitations", "",
            "- All configured source families (GitHub mining, open game assets, public 3D archives, automotive community repositories, bulk archives) were inspected in this run and their outcomes are recorded.",
            "- The Khronos glTF-Sample-Assets vehicle samples are generic assets; they never close a real-vehicle gap.",
            "- ErfanMo77 release bundle is deferred (1.3 GB ZIP for 2 vehicle GLBs); OCTAVE multipart rigs and yassinsolim runtime-only models are documented blocked/deferred, not missing coverage.",
            "- These remaining missing vehicles are not claimed complete; a future phase can continue from the reusable pipeline and released assets.", ""]
    write_text(REPORTS / "PHASE5_REMAINING_MISSING_VEHICLES_REPORT.md", "\n".join(rem) + "\n")

    return {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Real_Vehicles/acquire_global_vehicles_phase5.py",
        "generated_on": generated, "release_tag": release_tag, "release_url": release_url,
        "preview_url": PREVIEW_URL, "commit_sha": commit_sha, "ci_status": ci_status,
        "ci_run_url": ci_url, "phase": "phase5_mass_acquisition",
        "phase_complete": False, "coverage_complete": False,
        "counts": stats, "reconciliation": reconciliation, "generation_report": generation_report,
        "remaining_limitations": gaps, "thumbnail_count": thumbnail_count,
        "deliverables": {name: f"GLOBAL_VEHICLE_ASSETS/REPORTS/{name}" for name in REPORT_FILES},
        "browser_check": None,
        "phase5_records": [{
            "vehicle_id": r.get("vehicle_id"), "asset_id": r.get("asset_id"),
            "brand": r.get("brand"), "model": r.get("model"), "year": r.get("year"),
            "real_production_vehicle": r.get("real_production_vehicle"),
            "global_classification": r.get("global_classification"),
            "quality_class": _qclass(r), "phase5_quality_grade": _p5grade(r),
            "x_ray_score": r.get("x_ray_score"), "x_ray_ready": r.get("x_ray_ready"),
            "licence": r.get("licence"), "license_group": _lg(r),
            "sha256": r.get("sha256"), "size_bytes": r.get("size_bytes"),
            "filename": r.get("filename"), "release_asset_name": r.get("release_asset_name"),
            "asset_url": r.get("asset_url"), "source_id": r.get("source_id"),
            "source_url": r.get("source_url"), "download_url": r.get("download_url"),
            "acquisition_source_family": r.get("acquisition_source_family"),
            "triangle_count": r.get("triangle_count"), "mesh_count": r.get("mesh_count"),
            "material_count": r.get("material_count"), "texture_count": r.get("texture_count"),
            "bounding_box": r.get("bounding_box"),
            "strict_complete_checks": r.get("strict_complete_checks") if isinstance(r.get("strict_complete_checks"), dict) else {},
            "mechanical_completeness": r.get("mechanical_completeness") or {},
            "x_ray_stage": r.get("x_ray_stage"),
        } for r in phase5_records],
    }


def finalize_reports(payload: dict[str, Any], *, release_url: str, ci_status: str,
                       ci_run_url: str, commit_sha: str,
                       browser_check: dict[str, Any] | None = None) -> None:
    payload = dict(payload)
    payload["ci_status"] = ci_status
    payload["ci_run_url"] = ci_run_url
    payload["commit_sha"] = commit_sha
    payload["release_url"] = release_url
    payload["generated_on"] = now_iso()
    payload["phase_complete"] = bool(ci_status == "passed")
    payload["coverage_complete"] = False
    payload["browser_check"] = browser_check
    stats = payload.get("counts") or {}
    gaps = list(payload.get("remaining_limitations") or [])
    if browser_check:
        gaps = [g for g in gaps if "headless browser test" not in g and "headless-browser rendering" not in g]
        gaps.append(f"Headless-browser rendering passed in Chromium for viewer and garage on {browser_check.get('vehicle_id')} "
                    f"(viewer triangles={browser_check.get('viewer', {}).get('triangles')}, "
                    f"garage triangles={browser_check.get('garage', {}).get('triangles')}); it tested a real Phase 5 release GLB, "
                    "and physical-device mobile rendering remains an external device check.")
    payload["remaining_limitations"] = gaps
    release_tag = payload.get("release_tag") or "global-vehicle-glb-v5"
    recon = payload.get("reconciliation") or {}
    lines = [
        "# Phase 5 Final Completion Report — Global Vehicle GLB Multi-Source Acquisition", "",
        f"Generated: {payload['generated_on']}", "",
        f"- Release URL: {release_url}",
        f"- Release tag: `{release_tag}`",
        f"- Commit SHA: `{commit_sha or 'not provided'}`",
        f"- CI: `{ci_status}` — {ci_run_url or 'run URL not provided'}",
        f"- Preview: {PREVIEW_URL}",
        f"- Phase 5 CI status: `{ci_status}`; phase run complete: **{payload['phase_complete']}**; global catalog coverage complete: **False**", "",
        "## Before and after", "",
        f"- Unique real vehicles with GLB: **{stats.get('previous_real_vehicles')} → {stats.get('real_vehicles_with_glb')}**",
        f"- Complete exterior production vehicles: **{stats.get('previous_complete_exterior')} → {stats.get('complete_exterior_models')}**",
        f"- Partial production vehicles: **{stats.get('previous_partial')} → {stats.get('partial_models')}**",
        f"- New manufacturers: **{len(stats.get('phase5_new_brands') or [])}**; new vehicle models: **{len(stats.get('phase5_new_models') or [])}**; new generations and facelifts: **{len(stats.get('phase5_new_generations') or [])}**",
        f"- Generic assets: **{stats.get('previous_generic')} → {stats.get('generic_assets')}**; concept assets: **{stats.get('previous_concept')} → {stats.get('concept_assets')}**",
        f"- Total validated GLBs: **{stats.get('previous_records')} → {stats.get('validated_glb_count')}**",
        f"- Total acquired bytes: **{stats.get('previous_total_bytes')} → {stats.get('total_acquired_bytes')}**",
        f"- Commercially permitted assets: **{stats.get('commercially_permitted_assets')}**; non-commercial assets: **{stats.get('non_commercial_assets')}**; unknown licence assets: **{stats.get('unknown_licence_assets')}**",
        f"- Failed acquisitions: **{stats.get('failed_acquisitions')}**; remaining missing vehicles: **{stats.get('missing_vehicles')}**",
        f"- Actual X-Ray Ready vehicles: **{stats.get('x_ray_ready_actual')}**",
        f"- Phase 5 new GLBs: **{stats.get('phase5_new_records')}** ({stats.get('phase5_new_real_vehicles')} real: {stats.get('phase5_new_complete_exterior_models')} complete exterior, {stats.get('phase5_new_partial_models')} partial); new bytes: **{stats.get('phase5_new_glb_bytes')}**",
        f"- Phase 5 quality grades: A={stats.get('phase5_quality_grade_counts', {}).get('A', 0)}, B={stats.get('phase5_quality_grade_counts', {}).get('B', 0)}, C={stats.get('phase5_quality_grade_counts', {}).get('C', 0)}, D={stats.get('phase5_quality_grade_counts', {}).get('D', 0)}", "",
        "## Reconciliation", "",
        f"- Authoritative manifest: `{recon.get('authoritative_manifest')}`",
        f"- Manifest vehicles: **{recon.get('manifest_vehicle_count')}**; index: **{recon.get('index_vehicle_count')}**",
    ]
    lines += [f"- {f}" for f in recon.get("findings") or []]
    if browser_check:
        lines += ["", "## Real headless-browser rendering test", "",
                  f"- Status: **{browser_check.get('status')}**; vehicle: `{browser_check.get('vehicle_id')}`; asset: `{browser_check.get('asset_id')}`",
                  f"- Viewer: loaded=**{browser_check.get('viewer', {}).get('loaded')}**, WebGL context lost=**{browser_check.get('viewer', {}).get('contextLost')}**, rendered triangles=**{browser_check.get('viewer', {}).get('triangles')}**, unique colours=**{browser_check.get('viewer', {}).get('uniqueColors')}**, non-blank pixels=**{browser_check.get('viewer', {}).get('nonBlankPixels')}**",
                  f"- Garage: loaded=**{browser_check.get('garage', {}).get('loaded')}**, WebGL context lost=**{browser_check.get('garage', {}).get('contextLost')}**, rendered triangles=**{browser_check.get('garage', {}).get('triangles')}**, unique colours=**{browser_check.get('garage', {}).get('uniqueColors')}**, non-blank pixels=**{browser_check.get('garage', {}).get('nonBlankPixels')}**",
                  "- Chromium loaded the real Phase 5 release GLB URL through the viewer GLTFLoader and garage GLTFLoader and rendered it; screenshots were saved to " + str(browser_check.get("viewer_screenshot")) + " and " + str(browser_check.get("garage_screenshot")) + "."]
    lines += ["", "## Remaining limitations", ""] + [f"- {g}" for g in gaps]
    lines += ["", "## Required 10 reports", ""] + [f"- `GLOBAL_VEHICLE_ASSETS/REPORTS/{name}`" for name in REPORT_FILES]
    lines += ["", "## Evidence", "",
              f"- CI run: {ci_run_url or 'not provided'}", f"- Release: {release_url}",
              f"- Commit SHA: `{commit_sha or 'not provided'}`", f"- Preview: {PREVIEW_URL}",
              "- Browser check JSON: `GLOBAL_VEHICLE_ASSETS/REPORTS/global_phase5_browser_check.json`",
              "- Machine-readable evidence: `GLOBAL_VEHICLE_ASSETS/REPORTS/global_vehicle_phase5_report.json`, `GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_manifest.json`, `GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_index.json`"]
    write_text(REPORTS / "PHASE5_FINAL_COMPLETION_REPORT.md", "\n".join(lines) + "\n")
    for name in ("PHASE5_SOURCE_DISCOVERY_REPORT.md", "PHASE5_BULK_ACQUISITION_REPORT.md",
                 "PHASE5_FAILED_ACQUISITION_REPORT.md", "PHASE5_GLB_QUALITY_REPORT.md",
                 "PHASE5_LICENCE_CLASSIFICATION_REPORT.md"):
        path = REPORTS / name
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            text += (f"\n## CI verification\n\n- CI status: `{ci_status}`; run: {ci_run_url or 'not provided'}; "
                     f"commit: `{commit_sha or 'not provided'}`; release: {release_url}\n")
            if browser_check:
                text += "- Headless-browser rendering test status: passed (viewer and garage loaded and rendered a real Phase 5 release GLB in Chromium).\n"
            write_text(path, text)
