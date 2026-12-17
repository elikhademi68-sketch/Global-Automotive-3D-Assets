#!/usr/bin/env python3
"""The unified Phase 5.2 data quality and traceability audit.

Every finding is a defect in the committed data, with its asset or entity id, its
evidence and a severity:

  error    a reference that does not resolve, a missing identifier, a licence that is
           not allowed, a broken GLB record, an invalid compatibility evidence
           record, or a schema version that is not the current one;
  warning  missing provenance, an inconsistent vehicle metadata field, an OEM
           identification that is recorded but not verified;
  info     a documented gap that is not a defect (no OEM part number exists, no
           mechanically verified assembly exists).

The audit reads the whole relevant dataset - every asset in ASSET_INDEX.json, every
component record, every vehicle record, every exploded assembly, every edge of the
graph - and records how much it audited, so "zero findings" is only ever claimed
for data that was actually read.  It never edits anything.  Exit code 0: the tests
assert that no error finding exists.
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "data"
REPORTS = ROOT / "reports" / "phase5_2"
TOOLS = ROOT / "07_TOOLS_AND_CONVERSION" / "Intelligence"
for _path in (str(TOOLS), str(ROOT / "07_TOOLS_AND_CONVERSION" / "GLB_Optimization")):
    if _path not in sys.path:
        sys.path.insert(0, _path)
from schema_migrations import DOCUMENT_VERSIONS, check_document  # noqa: E402
from build_phase5_2_graph import entity_ids  # noqa: E402

GENERATED_BY = "07_TOOLS_AND_CONVERSION/Validation/audit_phase5_2.py"
AUDIT_PATH = DATA / "quality" / "audit_phase5_2.json"
ALLOWED_LICENCES = {"CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "Public-Domain", "External-Only-Unverified"}
SEVERITIES = ["error", "warning", "info"]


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


class Audit:
    def __init__(self) -> None:
        self.findings: list[dict[str, Any]] = []
        self.checked: dict[str, int] = defaultdict(int)

    def add(self, severity: str, kind: str, subject: str, message: str) -> None:
        self.findings.append({"severity": severity, "kind": kind, "subject": subject, "message": message})

    def counts(self) -> dict[str, int]:
        counts = Counter(f["severity"] for f in self.findings)
        return {severity: counts.get(severity, 0) for severity in SEVERITIES}


def audit() -> dict[str, Any]:
    audit_run = Audit()
    index = load_json(ROOT / "ASSET_INDEX.json") or {}
    assets = [a for a in (index.get("assets") or []) if isinstance(a, dict)]
    asset_ids = {str(a.get("asset_id")) for a in assets}
    audit_run.checked["assets"] = len(assets)

    # ---- 1. missing identifiers and duplicate assets
    seen_ids: Counter = Counter()
    hashes: dict[str, list[str]] = defaultdict(list)
    for asset in assets:
        asset_id = str(asset.get("asset_id") or "")
        seen_ids[asset_id] += 1
        if not asset_id:
            audit_run.add("error", "missing_identifier", "(asset without an id)", "ASSET_INDEX entry has no asset_id")
        for key in ("metadata_path", "sha256", "license_type", "asset_type"):
            if not asset.get(key):
                audit_run.add("error", "missing_identifier", asset_id, f"ASSET_INDEX entry has no {key}")
        sha = str(asset.get("sha256") or "")
        if sha:
            hashes[sha].append(asset_id)
        licence = str(asset.get("license_type") or "")
        if licence and licence not in ALLOWED_LICENCES:
            audit_run.add("error", "invalid_licence", asset_id, f"licence {licence!r} is not in the allowed set")
        status = str(asset.get("validation_status") or "")
        if status != "valid":
            audit_run.add("error", "broken_glb", asset_id, f"validation_status is {status!r}, not 'valid'")
    for asset_id, n in sorted(seen_ids.items()):
        if n > 1:
            audit_run.add("error", "duplicate_asset", asset_id, f"asset_id is used {n} times in ASSET_INDEX.json")
    for sha, ids in sorted(hashes.items()):
        if len(ids) > 1:
            audit_run.add("warning", "duplicate_asset", ", ".join(sorted(ids)),
                          f"{len(ids)} assets share the sha256 {sha[:12]}... (one stored file under several ids)")

    # ---- 2. GLB records and local files
    for asset in assets:
        asset_id = str(asset.get("asset_id") or "")
        meta_path = ROOT / str(asset.get("metadata_path") or "")
        meta = load_json(meta_path) if meta_path.is_file() else None
        if not isinstance(meta, dict):
            audit_run.add("error", "broken_glb", asset_id, f"metadata.json is missing or unreadable: {meta_path}")
            continue
        audit_run.checked["metadata_files_read"] += 1
        report = meta.get("glb_report") or {}
        if not report:
            audit_run.add("warning", "broken_glb", asset_id, "metadata.json has no glb_report")
        elif report.get("valid") is not True:
            audit_run.add("error", "broken_glb", asset_id, f"glb_report says valid={report.get('valid')!r}")
        if str(meta.get("license_type") or "") != str(asset.get("license_type") or ""):
            audit_run.add("error", "invalid_licence", asset_id, "metadata.json licence differs from the index")
        if str(asset.get("download_status") or "") == "downloaded":
            local = ROOT / str(asset.get("local_path") or "")
            audit_run.checked["local_files_checked"] += 1
            if not local.is_file():
                audit_run.add("error", "broken_glb", asset_id, f"local file is missing: {asset.get('local_path')}")
            elif int(local.stat().st_size) != int(asset.get("file_size_bytes") or -1):
                audit_run.add("error", "broken_glb", asset_id, "local file size differs from the index")
        elif not str(asset.get("asset_url") or "").startswith("https://"):
            audit_run.add("error", "broken_glb", asset_id, "release asset has no https asset_url")

    # ---- 3. provenance
    provenance = load_json(DATA / "provenance" / "asset_index.json") or {}
    provenance_ids = {str(e.get("asset_id")) for e in provenance.get("entries") or [] if isinstance(e, dict)}
    for asset_id in sorted(asset_ids - provenance_ids):
        audit_run.add("warning", "missing_provenance", asset_id, "no provenance entry in data/provenance/asset_index.json")
    for asset_id in sorted(provenance_ids - asset_ids):
        audit_run.add("error", "invalid_reference", asset_id, "provenance entry names an asset that is not stored")
    for entry in provenance.get("entries") or []:
        if not str(entry.get("source_url") or ""):
            audit_run.add("warning", "missing_provenance", str(entry.get("asset_id")), "provenance entry has no source_url")
    audit_run.checked["provenance_entries"] = len(provenance_ids)
    sources = (load_json(DATA / "provenance" / "sources.json") or {}).get("sources") or []
    for source in sources:
        if str(source.get("licence_type") or "") not in ALLOWED_LICENCES:
            audit_run.add("error", "invalid_licence", str(source.get("source_id")),
                          f"source licence {source.get('licence_type')!r} is not allowed")
    audit_run.checked["provenance_sources"] = len(sources)

    # ---- 4. vehicle metadata and hierarchy
    vehicles_index = (load_json(DATA / "vehicles" / "index.json") or {}).get("vehicles") or []
    makers_index = (load_json(DATA / "manufacturers" / "index.json") or {}).get("manufacturers") or []
    maker_ids = {str(m.get("id")) for m in makers_index}
    vehicle_ids: set[str] = set()
    for entry in vehicles_index:
        vid = str(entry.get("vehicle_id") or "")
        vehicle_ids.add(vid)
        record = load_json(ROOT / str(entry.get("path") or ""))
        if not isinstance(record, dict):
            audit_run.add("error", "invalid_reference", vid, f"vehicle record is missing: {entry.get('path')}")
            continue
        audit_run.checked["vehicle_records"] += 1
        if str(record.get("manufacturer_id") or "") not in maker_ids:
            audit_run.add("error", "invalid_reference", vid,
                          f"manufacturer_id {record.get('manufacturer_id')!r} is not a curated manufacturer")
        if record.get("market") not in {"foreign", "iran"}:
            audit_run.add("warning", "inconsistent_vehicle_metadata", vid, f"market is {record.get('market')!r}")
        vehicle_state = (record.get("compatible_components") or {}).get("state")
        if vehicle_state != "C":
            audit_run.add("warning", "inconsistent_vehicle_metadata", vid,
                          f"compatible_components.state is {vehicle_state!r}")
        source_record = ROOT / str(record.get("source_record") or "")
        if not source_record.is_file():
            audit_run.add("error", "incorrect_hierarchy_reference", vid,
                          f"source_record is missing: {record.get('source_record')}")
        year = record.get("model_year")
        if year is not None and not str(year).strip():
            audit_run.add("warning", "inconsistent_vehicle_metadata", vid, "model_year is an empty string")
        if record.get("brand_verified_asset_ids") and not set(record["brand_verified_asset_ids"]) <= asset_ids:
            audit_run.add("error", "invalid_reference", vid, "brand_verified_asset_ids names an asset that is not stored")
        for key in ("applicable_generic_component_asset_ids", "generic_proxy_asset_ids"):
            unknown = [a for a in record.get(key) or [] if str(a) not in asset_ids]
            if unknown:
                audit_run.add("error", "invalid_reference", vid, f"{key} names an asset that is not stored: {unknown[:3]}")
    hierarchy = load_json(DATA / "hierarchy" / "index.json") or {}
    for maker in hierarchy.get("manufacturers") or []:
        if str(maker.get("node_id") or "") not in maker_ids:
            audit_run.add("error", "incorrect_hierarchy_reference", str(maker.get("node_id")),
                          "hierarchy names a manufacturer that is not curated")
        for model in maker.get("models") or []:
            if str(model.get("vehicle_id") or "") not in vehicle_ids:
                audit_run.add("error", "incorrect_hierarchy_reference", str(model.get("vehicle_id")),
                              "hierarchy names a vehicle that is not stored")
    audit_run.checked["hierarchy_manufacturers"] = len(hierarchy.get("manufacturers") or [])

    # ---- 5. component records, exploded data and systems
    component_records: list[dict[str, Any]] = []
    for path in sorted((DATA / "components").glob("*.json")):
        doc = load_json(path) or {}
        problems = check_document("component", doc)
        for problem in problems:
            audit_run.add("error", "schema_version", path.name, problem)
        for record in doc.get("assets") or []:
            if not isinstance(record, dict):
                continue
            component_records.append(record)
            asset_id = str(record.get("asset_id") or "")
            if asset_id not in asset_ids:
                audit_run.add("error", "invalid_reference", asset_id, "component record names an asset that is not stored")
            if str(record.get("licence") or "") not in ALLOWED_LICENCES:
                audit_run.add("error", "invalid_licence", asset_id, f"licence {record.get('licence')!r} is not allowed")
            state = record.get("compatibility_state")
            if state in {"A", "B"} and not str(record.get("compatibility_evidence") or "").strip():
                audit_run.add("error", "invalid_compatibility_evidence", asset_id, f"state {state} has no evidence")
            if state == "A" and not record.get("oem_part_number"):
                audit_run.add("error", "invalid_compatibility_evidence", asset_id, "state A has no OEM part number")
            if state == "C" and record.get("oem_part_number"):
                audit_run.add("error", "invalid_compatibility_evidence", asset_id,
                              "state C carries an OEM part number")
    audit_run.checked["component_records"] = len(component_records)

    exploded_index = load_json(DATA / "exploded" / "index.json") or {}
    exploded_ids = {str(e.get("asset_id")) for e in exploded_index.get("assets") or []}
    for entry in exploded_index.get("assets") or []:
        path = ROOT / str(entry.get("metadata_path") or "")
        if not path.is_file():
            audit_run.add("error", "invalid_reference", str(entry.get("asset_id")),
                          f"exploded index points at a missing record: {entry.get('metadata_path')}")
        if str(entry.get("asset_id") or "") not in asset_ids:
            audit_run.add("error", "invalid_reference", str(entry.get("asset_id")),
                          "exploded index names an asset that is not stored")
    audit_run.checked["exploded_assemblies"] = len(exploded_ids)

    systems_doc = load_json(DATA / "systems" / "index.json") or {}
    for problem in check_document("systems", systems_doc):
        audit_run.add("error", "schema_version", "data/systems/index.json", problem)
    known_ids = entity_ids()
    systems_assets = systems_doc.get("assets") or {}
    component_asset_ids = {str(r.get("asset_id")) for r in component_records}
    for asset_id, system_id in systems_assets.items():
        if asset_id not in asset_ids:
            audit_run.add("error", "invalid_reference", asset_id, "data/systems/index.json names an asset that is not stored")
        if f"system:{system_id}" not in known_ids["system"]:
            audit_run.add("error", "invalid_reference", asset_id, f"unknown system {system_id!r}")
    missing_system = sorted((asset_ids & component_asset_ids) - set(systems_assets))
    for asset_id in missing_system:
        audit_run.add("error", "missing_identifier", asset_id, "a component asset has no system assignment")
    audit_run.checked["system_assignments"] = len(systems_assets)

    # ---- 6. mechanical validation, OEM identification, compatibility engine, graph, acquisition
    validation = load_json(DATA / "mechanical" / "validation.json") or {}
    for problem in check_document("mechanical_validation", validation):
        audit_run.add("error", "schema_version", "data/mechanical/validation.json", problem)
    validated = validation.get("assemblies") or {}
    for asset_id in sorted(exploded_ids - set(validated)):
        audit_run.add("error", "invalid_reference", asset_id, "an exploded assembly has no mechanical validation record")
    for asset_id, record in validated.items():
        states = record.get("states") or {}
        if states.get("MECHANICALLY_VERIFIED") and validation.get("rules") is None:
            audit_run.add("error", "invalid_compatibility_evidence", asset_id,
                          "MECHANICALLY_VERIFIED without the mechanical evidence rule")
        if states.get("MECHANICALLY_VERIFIED") and not (record.get("counts") or {}).get("parent_edges_with_evidence"):
            audit_run.add("error", "invalid_compatibility_evidence", asset_id,
                          "MECHANICALLY_VERIFIED with no parent edge carrying evidence")
        if states.get("VISUALLY_EXPLODED") and (record.get("counts") or {}).get("components", 0) < 2:
            audit_run.add("error", "invalid_compatibility_evidence", asset_id, "VISUALLY_EXPLODED on a single-node record")
    audit_run.checked["mechanical_validations"] = len(validated)

    oem = load_json(DATA / "oem" / "identifications.json") or {}
    for problem in check_document("oem_identification", oem):
        audit_run.add("error", "schema_version", "data/oem/identifications.json", problem)
    oem_assets = oem.get("assets") or {}
    for asset_id in sorted(asset_ids - set(oem_assets)):
        audit_run.add("error", "missing_identifier", asset_id, "an asset has no OEM identification record")
    for asset_id, record in oem_assets.items():
        confidence = str(record.get("confidence") or "")
        if confidence not in {"CONFIRMED", "HIGH_CONFIDENCE", "POSSIBLE", "UNKNOWN"}:
            audit_run.add("error", "schema_version", asset_id, f"unknown identification confidence {confidence!r}")
        if record.get("oem_part_numbers") and confidence == "UNKNOWN":
            audit_run.add("warning", "unverified_oem_identifier", asset_id,
                          "an OEM part number is recorded with confidence UNKNOWN")
        if record.get("manufacturer_ids") and confidence == "UNKNOWN":
            audit_run.add("warning", "unverified_oem_identifier", asset_id,
                          "a manufacturer identity is recorded with confidence UNKNOWN")
        if record.get("verification_status") == "verified" and not record.get("oem_part_numbers"):
            audit_run.add("error", "unverified_oem_identifier", asset_id,
                          "verification_status is verified but no OEM part number is recorded")
        if not str(record.get("evidence") or "").strip() or not str(record.get("source") or "").strip():
            audit_run.add("error", "missing_provenance", asset_id, "an OEM identification has no evidence or source")
        if confidence in {"CONFIRMED", "HIGH_CONFIDENCE"} and not record.get("vehicle_ids"):
            audit_run.add("error", "invalid_compatibility_evidence", asset_id,
                          f"confidence {confidence} without an applicable vehicle")
    with_part = sum(1 for r in oem_assets.values() if r.get("oem_part_numbers"))
    if not with_part:
        audit_run.add("info", "unverified_oem_identifier", "all assets",
                      "no OEM part number is recorded for any asset: the cross-reference drop is empty")
    audit_run.checked["oem_identifications"] = len(oem_assets)

    engine = load_json(DATA / "compatibility" / "engine.json") or {}
    for problem in check_document("compatibility_engine", engine):
        audit_run.add("error", "schema_version", "data/compatibility/engine.json", problem)
    assessments = engine.get("component_assessments") or {}
    compat_index = load_json(DATA / "compatibility" / "index.json") or {}
    index_counts = compat_index.get("counts") or {}
    engine_counts = ((engine.get("counts") or {}).get("components") or {})
    for state in ("A", "B", "C"):
        if int(engine_counts.get(state, 0)) != int(index_counts.get(state, 0)):
            audit_run.add("error", "invalid_compatibility_evidence", "compatibility",
                          f"engine {state} count {engine_counts.get(state, 0)} differs from the index "
                          f"{index_counts.get(state, 0)}")
    for asset_id, assessment in assessments.items():
        state = assessment.get("state")
        if state not in {"A", "B", "C", "D"}:
            audit_run.add("error", "invalid_compatibility_evidence", asset_id, f"unknown state {state!r}")
            continue
        if state == "A" and not assessment.get("oem_part_number"):
            audit_run.add("error", "invalid_compatibility_evidence", asset_id, "state A without an OEM part number")
        if state in {"A", "B"} and not assessment.get("compatible_vehicles"):
            audit_run.add("error", "invalid_compatibility_evidence", asset_id, f"state {state} without a vehicle")
        if not (assessment.get("evidence_trail") or []):
            audit_run.add("error", "invalid_compatibility_evidence", asset_id, "assessment has no evidence trail")
        score = assessment.get("confidence_score")
        if not isinstance(score, (int, float)) or not 0 <= score <= 100:
            audit_run.add("error", "invalid_compatibility_evidence", asset_id, f"confidence_score {score!r} out of range")
    for asset_id in sorted({str(r.get("asset_id")) for r in component_records} - set(assessments)):
        audit_run.add("error", "invalid_reference", asset_id, "a component asset has no compatibility assessment")
    audit_run.checked["compatibility_assessments"] = len(assessments)
    engine_vehicles = engine.get("vehicle_assessments") or {}
    for vehicle_id in sorted(vehicle_ids - set(engine_vehicles)):
        audit_run.add("error", "invalid_reference", vehicle_id, "a vehicle record has no compatibility assessment")
    audit_run.checked["vehicle_compatibility_assessments"] = len(engine_vehicles)
    if not ((engine.get("counts") or {}).get("vehicles") or {}).get("A"):
        audit_run.add("info", "invalid_compatibility_evidence", "all vehicles",
                      "no vehicle has a state A component: no OEM part number is recorded")

    graph_index = load_json(DATA / "graph" / "index.json") or {}
    for problem in check_document("entity_graph", graph_index):
        audit_run.add("error", "schema_version", "data/graph/index.json", problem)
    edges_doc = load_json(DATA / "graph" / "edges.json") or {}
    for problem in check_document("graph_edges", edges_doc):
        audit_run.add("error", "schema_version", "data/graph/edges.json", problem)
    by_type = {int(t["code"]): (str(t["from"]), str(t["to"])) for t in graph_index.get("edge_types") or []}
    for edge in edges_doc.get("edges") or []:
        code, source, target = edge[0], edge[1], edge[2]
        if code not in by_type:
            audit_run.add("error", "invalid_reference", str(source), f"edge type {code!r} is not declared")
            continue
        source_type, target_type = by_type[code]
        if source not in known_ids.get(source_type, set()):
            audit_run.add("error", "invalid_reference", str(source), f"edge {code} names an unknown {source_type}")
        if target not in known_ids.get(target_type, set()):
            audit_run.add("error", "invalid_reference", str(target), f"edge {code} names an unknown {target_type}")
    audit_run.checked["graph_edges"] = len(edges_doc.get("edges") or [])

    inventory = load_json(DATA / "acquisition" / "release_inventory.json") or {}
    for problem in check_document("release_inventory", inventory):
        audit_run.add("error", "schema_version", "data/acquisition/release_inventory.json", problem)
    for record in inventory.get("records") or []:
        if not record.get("url_ok"):
            audit_run.add("error", "missing_provenance", str(record.get("asset_id")),
                          f"release asset_url is not usable: {record.get('url_problem')}")
    release_ids = {str(r.get("asset_id")) for r in inventory.get("records") or []}
    if len(release_ids) != int((inventory.get("counts") or {}).get("release_assets", 0)):
        audit_run.add("error", "duplicate_asset", "data/acquisition/release_inventory.json",
                      "the release asset count differs from the number of records")
    audit_run.checked["release_assets_inventoried"] = len(release_ids)
    downloads = load_json(DATA / "acquisition" / "release_downloads.json") or {}
    for problem in check_document("release_downloads", downloads):
        audit_run.add("error", "schema_version", "data/acquisition/release_downloads.json", problem)
    for asset_id, record in (downloads.get("assets") or {}).items():
        if record.get("status") == "verified" and not record.get("verified_sha256"):
            audit_run.add("error", "missing_provenance", asset_id, "a verified download has no verified sha256")

    # ---- documents that must carry the current schema version
    documents = {
        "asset_index": ROOT / "ASSET_INDEX.json",
        "compatibility": DATA / "compatibility" / "index.json",
        "exploded_index": DATA / "exploded" / "index.json",
        "exploded_hierarchies": DATA / "exploded" / "hierarchies.json",
        "exploded_coverage": DATA / "exploded" / "coverage.json",
        "exploded_vehicle_coverage": DATA / "exploded" / "vehicle_coverage.json",
        "exploded_assemblies": DATA / "exploded" / "assemblies.json",
        "hierarchy": DATA / "hierarchy" / "index.json",
        "categories": DATA / "categories" / "index.json",
        "manufacturers_index": DATA / "manufacturers" / "index.json",
        "vehicles_index": DATA / "vehicles" / "index.json",
        "iran_vehicles": DATA / "iran_vehicles" / "index.json",
        "provenance_sources": DATA / "provenance" / "sources.json",
        "provenance_asset_index": DATA / "provenance" / "asset_index.json",
        "quality_audit": DATA / "quality" / "audit.json",
        "oem_cross_reference": DATA / "compatibility" / "oem_cross_reference.json",
        "oem_index": DATA / "oem" / "index.json",
        "systems": DATA / "systems" / "index.json",
        "mechanical_validation": DATA / "mechanical" / "validation.json",
        "compatibility_engine": DATA / "compatibility" / "engine.json",
        "entity_graph": DATA / "graph" / "index.json",
        "graph_edges": DATA / "graph" / "edges.json",
    }
    for kind, path in documents.items():
        doc = load_json(path)
        if doc is None:
            audit_run.add("error", "schema_version", str(path.relative_to(ROOT)),
                          f"document is missing (expected {DOCUMENT_VERSIONS[kind]})")
            continue
        for problem in check_document(kind, doc):
            audit_run.add("error", "schema_version", str(path.relative_to(ROOT)), problem)

    counts = audit_run.counts()
    by_kind = Counter(f["kind"] for f in audit_run.findings)
    doc = {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "note": "Unified data quality and traceability audit of the Phase 5.2 platform data: identifiers, duplicates, "
                "references, provenance, licences, GLB records, hierarchy, vehicle metadata, compatibility evidence, OEM "
                "identifiers and schema versions. Every finding is reported with its subject and its evidence; nothing "
                "is edited; an info finding is a documented gap, not a defect.",
        "severities": {
            "error": "a reference that does not resolve, a missing identifier, a licence or schema version defect, a "
                     "broken GLB record or invalid compatibility evidence",
            "warning": "missing provenance, an inconsistent vehicle metadata field, an unverified OEM identification",
            "info": "a documented gap: no OEM part number, no state A component",
        },
        "checked": dict(sorted(audit_run.checked.items())),
        "counts": {"findings": len(audit_run.findings), "by_severity": counts,
                   "by_kind": dict(sorted(by_kind.items()))},
        "findings": audit_run.findings,
    }
    write_json(AUDIT_PATH, doc)
    return doc


def write_report(doc: dict[str, Any]) -> None:
    counts = doc["counts"]
    severities = counts["by_severity"]
    lines = [
        "# Data quality and traceability audit (Phase 5.2)",
        "",
        "Generated by `07_TOOLS_AND_CONVERSION/Validation/audit_phase5_2.py`. The audit reads the whole",
        "relevant dataset and records what it audited, so a finding count is never claimed for data that",
        "was not read.",
        "",
        "## What was audited",
        "",
    ]
    lines += md_table(["Dataset", "Items audited"], [[k, v] for k, v in doc["checked"].items()])
    lines += [
        "",
        "## Findings by severity",
        "",
    ]
    lines += md_table(["Severity", "Findings", "What it means"],
                      [[s, severities.get(s, 0), doc["severities"][s]] for s in SEVERITIES])
    lines += ["", "## Findings by kind", ""]
    if counts["by_kind"]:
        lines += md_table(["Kind", "Findings"], [[k, v] for k, v in counts["by_kind"].items()])
    else:
        lines += ["No finding of any kind."]
    lines += ["", "## Findings", ""]
    if doc["findings"]:
        lines += md_table(["Severity", "Kind", "Subject", "Evidence"],
                          [[f["severity"], f["kind"], f["subject"], f["message"]] for f in doc["findings"][:120]])
        if len(doc["findings"]) > 120:
            lines += ["", f"… {len(doc['findings']) - 120} more findings are in `data/quality/audit_phase5_2.json`."]
    else:
        lines += ["No finding was recorded over the audited datasets above."]
    lines += [
        "",
        "## What this audit cannot verify",
        "",
        "- A GitHub Release asset's GLB is not in the checkout: its size, SHA-256 and geometry are recorded in",
        "  the index and metadata, and only a download run can verify them (Workstream A).",
        "- No source document is in the repository, so fitment, an OEM part number or a mechanical relationship",
        "  cannot be audited: their absence is recorded as an info finding, not as a defect.",
        "- Whether a source page is still live: the URL scheme and host are checked, not the page.",
        "",
    ]
    write_text(REPORTS / "DATA_QUALITY_AUDIT.md", "\n".join(lines))


def main() -> int:
    doc = audit()
    write_report(doc)
    counts = doc["counts"]
    print(f"phase5.2 audit: {counts['findings']} finding(s) over "
          f"{doc['checked'].get('assets', 0)} assets, "
          f"{doc['checked'].get('component_records', 0)} component records, "
          f"{doc['checked'].get('graph_edges', 0)} graph edges -> {counts['by_severity']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
