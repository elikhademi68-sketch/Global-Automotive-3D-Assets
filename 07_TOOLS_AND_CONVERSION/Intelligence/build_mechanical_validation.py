#!/usr/bin/env python3
"""Validate the mechanical assembly data of every exploded assembly record (Phase 5.2,
Workstream C).

Four validation states are recorded per assembly, and they are never treated as
interchangeable:

  STRUCTURALLY_VALID       the record's own structure holds: required fields, parent ids
                           and hierarchy chains resolve, transforms are finite, node ids
                           are unique, every mesh index is inside the GLB's mesh count,
                           the node references match the source GLB.
  VISUALLY_EXPLODED        an exploded layout exists: at least two nodes, the radial
                           basis, a positive offset factor and at least one non-zero
                           offset. A visualisation, nothing more.
  SEMANTICALLY_CLASSIFIED  at least one component name matched the system keyword table
                           in systems_taxonomy.py, with the matched word recorded. A
                           name classification, not a mechanical claim.
  MECHANICALLY_VERIFIED    only when the record claims a mechanical relationship
                           (mechanical_relationship_claimed true) AND every parent edge
                           carries a mechanical evidence record (a source URL and a
                           date). No source in the repository does, so this state is
                           false for every assembly and the reason is recorded.

Writes:
    data/mechanical/validation.json
    reports/phase5_2/MECHANICAL_VALIDATION_REPORT.md
It never edits an exploded record and never promotes an assembly to a state its
evidence does not support. Deterministic and idempotent.
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "data"
REPORTS = ROOT / "reports" / "phase5_2"
GLB_TOOLS = ROOT / "07_TOOLS_AND_CONVERSION" / "GLB_Optimization"
for _path in (str(HERE), str(GLB_TOOLS)):
    if _path not in sys.path:
        sys.path.insert(0, _path)
from exploded_view_builder import read_gltf_json  # noqa: E402
from systems_taxonomy import classify_component_name  # noqa: E402

GENERATED_BY = "07_TOOLS_AND_CONVERSION/Intelligence/build_mechanical_validation.py"
VALIDATION_PATH = DATA / "mechanical" / "validation.json"

STATES: dict[str, str] = {
    "STRUCTURALLY_VALID": "The record's own structure holds: required fields, parent ids and hierarchy chains resolve, "
                          "transforms are finite, node ids are unique, mesh references are inside the GLB, and the node "
                          "references match the source GLB.",
    "VISUALLY_EXPLODED": "An exploded layout exists: two or more nodes, basis computed_radial_from_assembly_centre, a "
                         "positive offset factor and at least one non-zero offset. A visualisation only.",
    "SEMANTICALLY_CLASSIFIED": "At least one component name matched the system keyword table, with the matched word "
                               "recorded. A name classification, not a mechanical claim.",
    "MECHANICALLY_VERIFIED": "Only when the record claims a mechanical relationship and every parent edge carries a "
                             "mechanical evidence record (source URL and date). No source in the repository does.",
}
STATES_ARE_NOT_INTERCHANGEABLE = (
    "The four states are separate facts: a structurally valid record is not a mechanical assembly, a visual exploded "
    "layout is not a mechanical assembly, and a semantic classification is not a mechanical assembly. Only "
    "MECHANICALLY_VERIFIED is a mechanical claim."
)
RULES = [
    "R1_required_fields: the record carries schema_version, assembly_id, asset_id, source, units, components and exploded_layout.",
    "R2_source_glb: the source GLB exists in the tree, its node and mesh counts match the record, and node_count equals the component count.",
    "R3_hierarchy: every parent_id, every assembly_hierarchy ancestor and the hierarchy tail resolve, and no parent cycle exists.",
    "R4_transforms: every local and world value is finite, every quaternion has a non-zero norm, every scale is non-zero.",
    "R5_node_ids: component ids are unique and every component id matches a node of the source GLB.",
    "R6_mesh_references: every mesh_index is inside the GLB mesh count and every node's mesh index matches the GLB node.",
    "R7_geometry: the assembly diagonal and offset factor are positive and the layout basis is the computed radial one.",
    "R8_grouping: a parent's hierarchy followed by the child equals the child's hierarchy; every component is reachable from a root.",
    "R9_spatial: world positions are finite, coincident positions are counted (a shared pivot is not an error), and the radial extent is reported.",
    "R10_identity: component id, name and mesh index are compared with the source GLB node; a name that differs is recorded.",
    "R11_completeness: an assembly is called complete only against a reference part list; none exists, so completeness is not_verifiable.",
    "R12_mechanical_evidence: MECHANICALLY_VERIFIED needs mechanical_relationship_claimed true and a parent-edge evidence record with URL and date.",
]
REQUIRED_RECORD_KEYS = ["schema_version", "assembly_id", "asset_id", "source", "units", "components", "exploded_layout"]
REQUIRED_COMPONENT_KEYS = ["component_id", "name", "parent_id", "local_position", "local_rotation", "local_scale",
                           "exploded_position", "evidence"]
CHECKS = {
    "R1_required_fields": "required fields present",
    "R2_source_glb": "source GLB present and counts agree",
    "R3_hierarchy": "parent ids, hierarchy chains and cycles",
    "R4_transforms": "finite transforms, quaternion norm, non-zero scale",
    "R5_node_ids": "component ids unique and present in the GLB",
    "R6_mesh_references": "mesh index inside the GLB mesh count and equal to the GLB node",
    "R7_geometry": "layout basis, diagonal and offset factor",
    "R8_grouping": "parent hierarchy consistency and reachability",
    "R9_spatial": "world positions finite, coincident pivots counted, radial extent",
    "R10_identity": "node name and mesh index against the source GLB",
    "R11_completeness": "completeness against a reference part list",
    "R12_mechanical_evidence": "mechanical relationship claim with evidence",
}
SEVERITIES = ["error", "warning", "info"]
MAX_LISTED = 20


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


def finite(values: Any, length: int) -> bool:
    return (isinstance(values, list) and len(values) == length
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v)) for v in values))


def norm(values: list[float]) -> float:
    return math.sqrt(sum(float(v) * float(v) for v in values))


# --------------------------------------------------------------------------- one record
def validate_assembly(asset_id: str, path: str, record: dict[str, Any]) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    info_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    check_status: dict[str, str] = {}

    def add(check: str, severity: str, message: str, component_id: str | None = None) -> None:
        if severity == "info":
            info_counts[check][message] += 1
            return
        findings.append({"check": check, "severity": severity, "component_id": component_id, "message": message})

    # R1 required fields
    missing = [key for key in REQUIRED_RECORD_KEYS if key not in record]
    components = [c for c in (record.get("components") or []) if isinstance(c, dict)]
    if missing:
        add("R1_required_fields", "error", f"record is missing {missing}")
    if not components:
        add("R1_required_fields", "error", "record has no components")
    for component in components:
        lacking = [key for key in REQUIRED_COMPONENT_KEYS if key not in component]
        if lacking:
            add("R1_required_fields", "error", f"component is missing {lacking}", str(component.get("component_id")))
    check_status["R1_required_fields"] = "fail" if any(f["check"] == "R1_required_fields" for f in findings) else "pass"

    # R2 source GLB
    source = record.get("source") if isinstance(record.get("source"), dict) else {}
    layout = record.get("exploded_layout") if isinstance(record.get("exploded_layout"), dict) else {}
    local_path = str(source.get("local_path") or "")
    glb_path = ROOT / local_path
    glb_doc: dict[str, Any] | None = None
    if not local_path.startswith("05_GLB_ASSETS/") or not glb_path.is_file():
        add("R2_source_glb", "error", f"source GLB is not a stored file: {local_path or 'null'}")
    else:
        try:
            glb_doc = read_gltf_json(glb_path)
        except Exception as exc:  # noqa: BLE001
            add("R2_source_glb", "error", f"source GLB could not be read: {exc}")
    glb_nodes: list[dict[str, Any]] = list((glb_doc or {}).get("nodes") or [])
    glb_meshes: list[dict[str, Any]] = list((glb_doc or {}).get("meshes") or [])
    mesh_count = int(source.get("mesh_count") or 0)
    if glb_doc is not None:
        if int(source.get("node_count") or 0) != len(glb_nodes):
            add("R2_source_glb", "error",
                f"source.node_count {source.get('node_count')} differs from the GLB's {len(glb_nodes)} nodes")
        if mesh_count != len(glb_meshes):
            add("R2_source_glb", "error",
                f"source.mesh_count {source.get('mesh_count')} differs from the GLB's {len(glb_meshes)} meshes")
        if len(components) != len(glb_nodes):
            add("R2_source_glb", "warning",
                f"record has {len(components)} components but the GLB has {len(glb_nodes)} nodes "
                f"({max(0, len(glb_nodes) - len(components))} node(s) are not reachable from a scene root)")
    check_status["R2_source_glb"] = "fail" if any(f["check"] == "R2_source_glb" for f in findings) else (
        "pass" if glb_doc is not None else "not_verifiable")

    # R3 hierarchy
    by_id = {str(c.get("component_id")): c for c in components}
    ids = set(by_id)
    roots = []
    children: dict[str, list[str]] = defaultdict(list)
    for cid, component in by_id.items():
        parent = component.get("parent_id")
        if parent is None:
            roots.append(cid)
        elif str(parent) not in ids:
            add("R3_hierarchy", "error", f"parent {parent!r} is not a component of this record", cid)
        elif str(parent) == cid:
            add("R3_hierarchy", "error", "component is its own parent", cid)
        else:
            children[str(parent)].append(cid)
        chain = [str(a) for a in (component.get("assembly_hierarchy") or [])]
        for ancestor in chain:
            if ancestor not in ids:
                add("R3_hierarchy", "error", f"hierarchy names unknown component {ancestor!r}", cid)
        if chain and chain[-1] != cid:
            add("R3_hierarchy", "error", "hierarchy does not end at the component", cid)
        if parent is not None and str(parent) in ids:
            parent_chain = [str(a) for a in (by_id[str(parent)].get("assembly_hierarchy") or [])]
            if chain != parent_chain + [cid]:
                add("R3_hierarchy", "error", "hierarchy is not the parent's hierarchy plus this component", cid)
        # cycle detection by walking parents
        walk, seen = cid, {cid}
        while True:
            up = by_id.get(walk, {}).get("parent_id")
            if up is None or str(up) not in ids:
                break
            if str(up) in seen:
                add("R3_hierarchy", "error", "parent cycle", cid)
                break
            seen.add(str(up))
            walk = str(up)
    # reachability from roots
    reachable: set[str] = set()
    stack = list(roots)
    while stack:
        current = stack.pop()
        if current in reachable:
            continue
        reachable.add(current)
        stack.extend(children.get(current, []))
    unreachable = sorted(ids - reachable)
    for cid in unreachable:
        add("R3_hierarchy", "error", "component is not reachable from a root", cid)
    reachable_ratio = (len(reachable) / len(ids)) if ids else 1.0
    check_status["R3_hierarchy"] = "fail" if any(f["check"] == "R3_hierarchy" for f in findings) else "pass"

    # R4 transforms
    for cid, component in by_id.items():
        for key, length in (("local_position", 3), ("local_rotation", 4), ("local_scale", 3),
                            ("world_position", 3), ("exploded_position", 3)):
            if key in component and component[key] is not None and not finite(component[key], length):
                add("R4_transforms", "error", f"{key} is not {length} finite numbers: {component[key]!r}", cid)
        rotation = component.get("local_rotation")
        if finite(rotation, 4):
            magnitude = norm(rotation)
            if magnitude < 1e-6:
                add("R4_transforms", "error", "rotation quaternion has zero norm", cid)
            elif abs(magnitude - 1.0) > 0.01:
                add("R4_transforms", "warning", f"rotation quaternion norm is {round(magnitude, 5)}, not 1", cid)
        scale = component.get("local_scale")
        if finite(scale, 3) and any(abs(float(v)) < 1e-9 for v in scale):
            add("R4_transforms", "warning", f"scale has a zero component: {scale}", cid)
    check_status["R4_transforms"] = "fail" if any(f["check"] == "R4_transforms" for f in findings) else (
        "warning" if info_counts["R4_transforms"] else "pass")

    # R5 node ids
    if len(ids) != len(components):
        counts: dict[str, int] = defaultdict(int)
        for component in components:
            counts[str(component.get("component_id"))] += 1
        for cid, n in sorted(counts.items()):
            if n > 1:
                add("R5_node_ids", "error", f"component id is used {n} times", cid)
    name_counts: dict[str, int] = defaultdict(int)
    for component in components:
        name_counts[str(component.get("name") or "")] += 1
        cid = str(component.get("component_id") or "")
        if cid.startswith("node-") and cid[5:].isdigit() and glb_doc is not None:
            index = int(cid[5:])
            if index >= len(glb_nodes):
                add("R5_node_ids", "error", f"node index {index} is outside the GLB's {len(glb_nodes)} nodes", cid)
    duplicate_names = sum(1 for n in name_counts.values() if n > 1)
    if duplicate_names:
        add("R5_node_ids", "info", "components sharing a name across the assembly (the viewer must reference the node index, not the name)")
    check_status["R5_node_ids"] = "fail" if any(f["check"] == "R5_node_ids" for f in findings) else "pass"

    # R6 mesh references
    mesh_refs: set[int] = set()
    for cid, component in by_id.items():
        mesh_index = component.get("mesh_index")
        if mesh_index is None:
            continue
        if not isinstance(mesh_index, int):
            add("R6_mesh_references", "error", f"mesh_index is not an integer: {mesh_index!r}", cid)
            continue
        mesh_refs.add(mesh_index)
        if mesh_count and mesh_index >= mesh_count:
            add("R6_mesh_references", "error", f"mesh_index {mesh_index} is outside the record's {mesh_count} meshes", cid)
        if glb_doc is not None and cid.startswith("node-") and cid[5:].isdigit():
            index = int(cid[5:])
            if index < len(glb_nodes):
                glb_mesh = glb_nodes[index].get("mesh")
                if glb_mesh is None:
                    add("R6_mesh_references", "error", "record gives a mesh_index but the GLB node has no mesh", cid)
                elif int(glb_mesh) != mesh_index:
                    add("R6_mesh_references", "error",
                        f"mesh_index {mesh_index} differs from the GLB node's mesh {glb_mesh}", cid)
    unused_meshes = max(0, mesh_count - len(mesh_refs))
    if unused_meshes:
        add("R6_mesh_references", "info", f"GLB meshes that no node references (counted, not an error): {unused_meshes}")
    check_status["R6_mesh_references"] = "fail" if any(f["check"] == "R6_mesh_references" for f in findings) else "pass"

    # R7 geometry
    basis = layout.get("basis")
    diagonal = layout.get("assembly_diagonal")
    factor = layout.get("offset_factor")
    centre = layout.get("assembly_centre")
    if basis != "computed_radial_from_assembly_centre":
        add("R7_geometry", "warning", f"layout basis is {basis!r}, not computed_radial_from_assembly_centre")
    if not isinstance(diagonal, (int, float)) or isinstance(diagonal, bool) or not math.isfinite(float(diagonal)) or float(diagonal) <= 0:
        add("R7_geometry", "error", f"assembly_diagonal is not positive: {diagonal!r}")
    if not isinstance(factor, (int, float)) or isinstance(factor, bool) or not math.isfinite(float(factor)) or float(factor) <= 0:
        add("R7_geometry", "error", f"offset_factor is not positive: {factor!r}")
    if not finite(centre, 3):
        add("R7_geometry", "error", f"assembly_centre is not 3 finite numbers: {centre!r}")
    zero_offsets = 0
    for cid, component in by_id.items():
        offset = component.get("exploded_offset")
        if finite(offset, 3):
            if norm(offset) < 1e-9:
                zero_offsets += 1
            if finite(centre, 3) and finite(component.get("exploded_position"), 3):
                expected = [float(offset[i]) for i in range(3)]
                actual = [float(component["exploded_position"][i]) - float(component["world_position"][i])
                          for i in range(3)] if finite(component.get("world_position"), 3) else None
                if actual is not None and max(abs(actual[i] - expected[i]) for i in range(3)) > 1e-3:
                    add("R7_geometry", "warning", "exploded_position is not world_position plus exploded_offset", cid)
    if zero_offsets:
        add("R7_geometry", "info", f"components whose exploded offset is zero (at the assembly centre): {zero_offsets}")
    check_status["R7_geometry"] = "fail" if any(f["check"] == "R7_geometry" for f in findings) else "pass"

    # R8 grouping
    for cid in sorted(ids):
        component = by_id[cid]
        if component.get("parent_id") is None and (component.get("assembly_hierarchy") or []) != [cid]:
            add("R8_grouping", "error", "a root component's hierarchy is not just itself", cid)
        if component.get("mesh_index") is None and not children.get(cid):
            add("R8_grouping", "info", "component with neither a mesh nor a child (a glTF transform or empty node)")
    group_nodes = sum(1 for cid in ids if children.get(cid))
    mesh_nodes = sum(1 for cid in ids if by_id[cid].get("mesh_index") is not None)
    check_status["R8_grouping"] = "fail" if any(f["check"] == "R8_grouping" for f in findings) else "pass"

    # R9 spatial
    positions = {cid: [float(v) for v in by_id[cid]["world_position"]]
                 for cid in ids if finite(by_id[cid].get("world_position"), 3)}
    coincident = 0
    ordered = sorted(positions)
    for i, a in enumerate(ordered):
        for b in ordered[i + 1:]:
            if math.dist(positions[a], positions[b]) < 1e-6:
                coincident += 1
    if coincident:
        add("R9_spatial", "info", f"component pairs sharing exactly the same world position (a shared pivot): {coincident}")
    radial_extent = 0.0
    if positions and finite(centre, 3):
        radial_extent = max(math.dist(positions[cid], [float(v) for v in centre]) for cid in positions)
    if len(positions) > 1 and radial_extent < 1e-9:
        add("R9_spatial", "warning", "every component sits at the same world position")
    check_status["R9_spatial"] = "fail" if any(f["check"] == "R9_spatial" for f in findings) else "pass"

    # R10 identity against the source GLB
    name_mismatch = 0
    identity_checked = 0
    if glb_doc is not None:
        for cid in sorted(ids):
            component = by_id[cid]
            if not (cid.startswith("node-") and cid[5:].isdigit()):
                continue
            index = int(cid[5:])
            if index >= len(glb_nodes):
                continue
            identity_checked += 1
            glb_name = glb_nodes[index].get("name")
            if glb_name is not None and str(glb_name) != str(component.get("name")):
                name_mismatch += 1
                add("R10_identity", "warning",
                    f"record name {component.get('name')!r} differs from the GLB node name {glb_name!r}", cid)
        identity_confidence = "high" if identity_checked == len(ids) and not name_mismatch else (
            "medium" if identity_checked == len(ids) else "low")
    else:
        identity_confidence = "unknown"
    check_status["R10_identity"] = "fail" if any(f["check"] == "R10_identity" for f in findings) else (
        "warning" if name_mismatch else ("pass" if glb_doc is not None else "not_verifiable"))

    # R11 completeness: no reference part list exists
    completeness = {
        "status": "not_verifiable",
        "reason": "No source in the repository lists the parts a vehicle must contain, so an assembly is neither "
                  "complete nor incomplete against a reference part list.",
        "reference_part_list": None,
    }
    check_status["R11_completeness"] = "not_verifiable"

    # R12 mechanical evidence
    claimed = layout.get("mechanical_relationship_claimed") is True
    edges_with_evidence = 0
    parent_edges = 0
    for cid, component in by_id.items():
        if component.get("parent_id") is None:
            continue
        parent_edges += 1
        evidence = component.get("mechanical_evidence")
        if isinstance(evidence, dict):
            url = str(evidence.get("evidence_url") or "")
            date = str(evidence.get("evidence_date") or "")
            if url.startswith("https://") and date:
                edges_with_evidence += 1
    mechanically_verified = claimed and parent_edges > 0 and edges_with_evidence == parent_edges
    if not claimed:
        add("R12_mechanical_evidence", "info", "the record states mechanical_relationship_claimed false (a radial visualisation)")
    if not parent_edges:
        add("R12_mechanical_evidence", "info", "the record has no parent edge, so no mechanical relationship exists to verify")
    elif edges_with_evidence < parent_edges:
        add("R12_mechanical_evidence", "info", "no parent edge carries a mechanical evidence record with URL and date")
    check_status["R12_mechanical_evidence"] = "pass" if mechanically_verified else "not_verifiable"

    # Semantic classification (R13) is not a record check: a component name that matches no keyword
    # is counted, never treated as a defect.
    semantic_by_system: dict[str, int] = defaultdict(int)
    classified = 0
    for cid in sorted(ids):
        result = classify_component_name(str(by_id[cid].get("name") or ""))
        if result["system"]:
            classified += 1
            semantic_by_system[str(result["system"])] += 1
    unclassified = len(ids) - classified

    # The per-check status follows the findings: an error fails the check, a warning marks it,
    # a check with no reference data to compare against stays not_verifiable.
    for check in CHECKS:
        severities = {f["severity"] for f in findings if f["check"] == check}
        if "error" in severities:
            check_status[check] = "fail"
        elif "warning" in severities:
            check_status[check] = "warning"
        elif check in ("R11_completeness", "R12_mechanical_evidence"):
            check_status[check] = "not_verifiable"
        elif check in ("R2_source_glb", "R10_identity") and glb_doc is None:
            check_status[check] = "not_verifiable"
        else:
            check_status[check] = "pass"

    errors = sum(1 for f in findings if f["severity"] == "error")
    warnings = sum(1 for f in findings if f["severity"] == "warning")
    states = {
        "STRUCTURALLY_VALID": errors == 0,
        "VISUALLY_EXPLODED": bool(len(components) >= 2
                                  and basis == "computed_radial_from_assembly_centre"
                                  and isinstance(factor, (int, float)) and float(factor) > 0
                                  and any(finite(c.get("exploded_offset"), 3) and norm(c["exploded_offset"]) > 1e-9
                                          for c in components)),
        "SEMANTICALLY_CLASSIFIED": classified > 0,
        "MECHANICALLY_VERIFIED": bool(mechanically_verified),
    }
    return {
        "asset_id": asset_id,
        "assembly_id": record.get("assembly_id"),
        "metadata_path": path,
        "source": {"local_path": local_path, "glb_readable": glb_doc is not None,
                   "node_count": len(glb_nodes) if glb_doc is not None else source.get("node_count"),
                   "mesh_count": len(glb_meshes) if glb_doc is not None else mesh_count},
        "states": states,
        "counts": {"components": len(components), "roots": len(roots), "group_nodes": group_nodes,
                   "mesh_nodes": mesh_nodes, "parent_edges": parent_edges, "parent_edges_with_evidence": edges_with_evidence,
                   "duplicate_name_groups": duplicate_names, "coincident_position_pairs": coincident,
                   "unreachable_components": len(unreachable), "identity_checked": identity_checked,
                   "name_mismatches": name_mismatch},
        "identity_confidence": identity_confidence,
        "reachability_ratio": round(reachability_ratio, 5),
        "radial_extent_model_units": round(radial_extent, 5),
        "semantic": {"classified_components": classified, "unclassified_components": unclassified,
                     "by_system": dict(sorted(semantic_by_system.items())),
                     "basis": "component name keyword table in systems_taxonomy.py (a name classification)"},
        "completeness": completeness,
        "checks": [{"check": check, "description": CHECKS[check], "status": check_status.get(check, "not_verifiable")}
                   for check in CHECKS],
        "info_counts": {check: dict(sorted(values.items())) for check, values in sorted(info_counts.items()) if values},
        "findings": findings[:MAX_LISTED],
        "findings_listed": min(len(findings), MAX_LISTED),
        "findings_total": len(findings),
        "worst_severity": "error" if errors else ("warning" if warnings else None),
    }


# --------------------------------------------------------------------------- all records
def validate_all() -> dict[str, Any]:
    exploded_index = load_json(DATA / "exploded" / "index.json") or {}
    assemblies: dict[str, Any] = {}
    state_counts = {name: 0 for name in STATES}
    severity_counts = {name: 0 for name in SEVERITIES}
    check_totals: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    identity_counts: dict[str, int] = defaultdict(int)
    semantic_systems: dict[str, int] = defaultdict(int)
    for entry in exploded_index.get("assets") or []:
        asset_id = str(entry.get("asset_id"))
        rel = str(entry.get("metadata_path") or "")
        record = load_json(ROOT / rel)
        if not isinstance(record, dict):
            assemblies[asset_id] = {"asset_id": asset_id, "metadata_path": rel, "unreadable": True,
                                    "states": {name: False for name in STATES}}
            continue
        result = validate_assembly(asset_id, rel, record)
        assemblies[asset_id] = result
        for name, value in result["states"].items():
            state_counts[name] += 1 if value else 0
        for finding in result["findings"]:
            severity_counts[finding["severity"]] += 1
        for check in result["checks"]:
            check_totals[check["check"]][check["status"]] += 1
        identity_counts[result["identity_confidence"]] += 1
        for system, count in result["semantic"]["by_system"].items():
            semantic_systems[system] += count
    doc = {
        "schema_version": "1.1",
        "generated_by": GENERATED_BY,
        "note": "Validation of every exploded assembly record against the record itself, its source GLB and the system "
                "keyword table. Four states are recorded and they are never interchangeable; only MECHANICALLY_VERIFIED "
                "is a mechanical claim, and it is false for every assembly because no source documents the relationships.",
        "states": STATES,
        "states_are_not_interchangeable": STATES_ARE_NOT_INTERCHANGEABLE,
        "promotion_rule": "A state is set only by its own rule: STRUCTURALLY_VALID by no error finding in R1 to R12, "
                          "VISUALLY_EXPLODED by the radial layout facts, SEMANTICALLY_CLASSIFIED by a component name "
                          "match, MECHANICALLY_VERIFIED by the mechanical claim plus a parent-edge evidence record.",
        "rules": RULES,
        "checks": CHECKS,
        "counts": {
            "assemblies_validated": len(assemblies),
            "states": state_counts,
            "findings_by_severity": severity_counts,
            "checks": {check: dict(sorted(values.items())) for check, values in sorted(check_totals.items())},
            "identity_confidence": dict(sorted(identity_counts.items())),
            "semantic_systems": dict(sorted(semantic_systems.items())),
        },
        "assemblies": dict(sorted(assemblies.items())),
    }
    write_json(VALIDATION_PATH, doc)
    return doc


# --------------------------------------------------------------------------- report
def write_report(doc: dict[str, Any]) -> None:
    counts = doc.get("counts") or {}
    states = counts.get("states") or {}
    checks = counts.get("checks") or {}
    assemblies = doc.get("assemblies") or {}
    lines = [
        "# Mechanical validation report (Phase 5.2)",
        "",
        "Generated by `07_TOOLS_AND_CONVERSION/Intelligence/build_mechanical_validation.py` from every",
        "exploded assembly record in `06_METADATA/Exploded_Views`, its source GLB in `05_GLB_ASSETS` and",
        "`data/exploded/index.json`. Nothing is edited: the report records what the committed records",
        "contain.",
        "",
        "## The four validation states",
        "",
    ]
    lines += md_table(["State", "Assemblies", "Meaning"], [
        [name, states.get(name, 0), meaning] for name, meaning in doc["states"].items()
    ])
    lines += [
        "",
        f"**{doc['states_are_not_interchangeable']}**",
        "",
        "## Checks",
        "",
    ]
    lines += md_table(["Check", "What it validates", "Pass", "Warning", "Fail", "Not verifiable"], [
        [check, doc["checks"][check], (checks.get(check) or {}).get("pass", 0),
         (checks.get(check) or {}).get("warning", 0), (checks.get(check) or {}).get("fail", 0),
         (checks.get(check) or {}).get("not_verifiable", 0)]
        for check in doc["checks"]
    ])
    sev = counts.get("findings_by_severity") or {}
    lines += [
        "",
        f"- Findings listed individually: error **{sev.get('error', 0)}**, warning **{sev.get('warning', 0)}**.",
        f"- Assemblies validated: **{counts.get('assemblies_validated', 0)}**.",
        f"- Identity confidence of the node references: {', '.join(f'{k}: {v}' for k, v in (counts.get('identity_confidence') or {}).items())}.",
        "",
        "Info findings (a shared pivot, an unreferenced mesh, a component name with no system keyword) are",
        "counted per assembly under `info_counts`; they are not defects.",
        "",
        "## What each state means for an assembly",
        "",
    ]
    names = ["STRUCTURALLY_VALID", "VISUALLY_EXPLODED", "SEMANTICALLY_CLASSIFIED", "MECHANICALLY_VERIFIED"]
    lines += md_table(["Asset", "Assembly"] + names, [
        [a.get("asset_id"), a.get("assembly_id")] + [a.get("states", {}).get(n) for n in names]
        for a in list(assemblies.values())[:60]
    ])
    if len(assemblies) > 60:
        lines += ["", f"… the other {len(assemblies) - 60} assemblies are in `data/mechanical/validation.json`."]
    lines += [
        "",
        "## The mechanical evidence rule",
        "",
        "MECHANICALLY_VERIFIED is set only when the record claims a mechanical relationship",
        "(`mechanical_relationship_claimed` true) **and** every parent edge carries a mechanical evidence",
        "record with an https source URL and a date. Every record in the repository states",
        "`mechanical_relationship_claimed: false` and its evidence text is the glTF node transform and",
        "parent chain, not a mechanical document. No assembly is therefore mechanically verified, and the",
        "report does not promote one because it looks like an assembly.",
        "",
        "## Completeness",
        "",
        "Completeness is checked against a reference part list, and no source in the repository states one.",
        "The state is `not_verifiable` for every assembly: neither complete nor incomplete is claimed.",
        "",
    ]
    write_text(REPORTS / "MECHANICAL_VALIDATION_REPORT.md", "\n".join(lines))


def main() -> int:
    doc = validate_all()
    write_report(doc)
    counts = doc["counts"]
    print(f"mechanical validation: {counts['assemblies_validated']} assemblies, "
          + ", ".join(f"{k} {v}" for k, v in counts["states"].items())
          + f", findings {counts['findings_by_severity']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
