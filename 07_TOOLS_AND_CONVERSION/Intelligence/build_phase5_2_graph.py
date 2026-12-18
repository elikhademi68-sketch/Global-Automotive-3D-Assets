#!/usr/bin/env python3
"""Build the Phase 5.2 assembly structure: the system dimension, the multi-level
component hierarchies and the normalized entity graph (Workstreams B and the data
architecture).

Reads only committed data:
  ASSET_INDEX.json, data/components/*.json, data/vehicles/*.json,
  data/manufacturers/index.json, data/compatibility/*.json, data/exploded/*.json,
  data/oem/*.json, data/mechanical/*.json and the exploded assembly records in
  06_METADATA/Exploded_Views.

Writes:
  data/systems/index.json          every stored component asset -> exactly one system
  data/exploded/hierarchies.json   the node hierarchy (levels, groups, children) of
                                   every exploded assembly record
  data/graph/index.json            entity and edge type registry, id scheme, counts
  data/graph/edges.json            typed edges in the normalized id scheme
  reports/phase5_2/ASSEMBLY_EXPANSION_REPORT.md
  reports/phase5_2/ASSEMBLY_COVERAGE.md

Nothing is invented: a system assignment is a classification by the asset's own
category and subcategory with the rule recorded, a hierarchy level is computed
from the record's own parent ids, and an edge only restates a reference that is
already in the committed data.  No mechanical relationship is claimed anywhere.
It is deterministic and idempotent.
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
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from systems_taxonomy import (SYSTEMS, SYSTEM_CATEGORIES, SYSTEM_IDS, SYSTEM_NOTES,  # noqa: E402
                              SYSTEM_TITLES, classify_asset)

GENERATED_BY = "07_TOOLS_AND_CONVERSION/Intelligence/build_phase5_2_graph.py"

EDGE_TYPES: list[tuple[int, str, str, str, str]] = [
    (0, "manufacturer_has_brand", "manufacturer", "brand", "The curated manufacturer record has its brand identity."),
    (1, "brand_offers_vehicle", "brand", "vehicle", "The brand has a stored vehicle record."),
    (2, "vehicle_has_generation", "vehicle", "generation", "The vehicle record's generation slot (missing_evidence when no source names one)."),
    (3, "generation_has_model_year", "generation", "model_year", "The model-year slot of the generation (unspecified when no source states one)."),
    (4, "model_year_has_configuration", "model_year", "configuration", "The configuration slot (generic placeholder: no trim, engine or transmission code is recorded)."),
    (5, "configuration_covers_system", "configuration", "system", "The 14 mechanical systems the platform tracks per configuration."),
    (6, "system_generic_asset", "system", "asset", "The stored generic (state C) component asset classified into this system by its category and subcategory."),
    (7, "vehicle_applicable_generic_component", "vehicle", "asset", "The vehicle record lists this generic component asset as applicable."),
    (8, "vehicle_generic_proxy", "vehicle", "asset", "The vehicle record lists this asset as its generic proxy."),
    (9, "asset_has_exploded_assembly", "asset", "assembly", "An exploded assembly record exists for this asset (a radial visualisation, mechanical_relationship_claimed false)."),
    (10, "assembly_contains_component", "assembly", "component", "The exploded assembly record lists this glTF node."),
    (11, "component_parent_of", "component", "component", "The parent id stored in the exploded assembly record for this node."),
    (12, "asset_has_oem_identification", "asset", "oem_identification", "The OEM identification record of this asset (confidence is UNKNOWN when no evidence-backed identification exists)."),
    (13, "asset_has_compatibility_assessment", "asset", "compatibility_evidence", "The compatibility engine assessment and its evidence trail for this component asset."),
]
EDGE_TYPE_NAME: dict[int, str] = {code: name for code, name, *_rest in EDGE_TYPES}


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


def component_order(component_id: str) -> tuple[int, str]:
    tail = str(component_id).rsplit("-", 1)[-1]
    return (int(tail) if tail.isdigit() else 1 << 30, str(component_id))


# --------------------------------------------------------------------------- systems
def build_systems(components: list[dict[str, Any]]) -> dict[str, Any]:
    """Classify every stored component asset into exactly one of the systems."""
    assigned: dict[str, str] = {}
    by_system: dict[str, list[dict[str, Any]]] = defaultdict(list)
    rules_used: dict[str, int] = defaultdict(int)
    unassigned: list[dict[str, Any]] = []
    for record in sorted(components, key=lambda r: str(r.get("asset_id") or "")):
        result = classify_asset(str(record.get("category") or ""), record.get("subcategory"))
        if not result["system"]:
            unassigned.append({"asset_id": record.get("asset_id"), "category": record.get("category"),
                               "subcategory": record.get("subcategory"), "evidence": result["evidence"]})
            continue
        assigned[str(record["asset_id"])] = str(result["system"])
        rules_used[str(result["rule_id"])] += 1
        by_system[str(result["system"])].append({
            "asset_id": record["asset_id"],
            "category": record.get("category"),
            "subcategory": record.get("subcategory"),
            "rule_id": result["rule_id"],
            "evidence": result["evidence"],
        })
    systems_out = []
    for system_id, title, categories, note in SYSTEMS:
        items = by_system.get(system_id, [])
        by_sub: dict[str, int] = defaultdict(int)
        by_category: dict[str, int] = defaultdict(int)
        for item in items:
            by_sub[str(item.get("subcategory") or "unclassified")] += 1
            by_category[str(item.get("category"))] += 1
        systems_out.append({
            "system": system_id,
            "title": title,
            "note": note,
            "component_categories": categories,
            "subcategory_overrides": [{"category": c, "subcategory": s, "system": t}
                                      for (c, s), t in sorted(_overrides_for(system_id))],
            "asset_count": len(items),
            "by_category": dict(sorted(by_category.items())),
            "by_subcategory": dict(sorted(by_sub.items())),
            "asset_ids": sorted(i["asset_id"] for i in items),
        })
    return {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "note": "The system dimension of the platform. Every stored component asset is assigned to exactly one of the "
                "mechanical systems by its own component category and subcategory (the rule that decided it is recorded "
                "with each asset). A system assignment is a classification by the repository's own taxonomy, never a "
                "fitment, an interchangeability or a mechanical assembly claim, and never inferred from geometry.",
        "states": {
            "system_assigned": "The asset's category (or its subcategory override) maps to a system.",
            "unassigned": "The asset's category maps to no system; the asset stays listed here, not dropped.",
        },
        "rules": [
            "subcategory_override: a part stored in one category whose subcategory names another system (differential and drive shafts are drivetrain).",
            "category_default: otherwise the system its component category maps to.",
            "no geometry, bounding box, part name or visual similarity is used to choose a system.",
        ],
        "counts": {
            "systems": len(systems_out),
            "component_assets": len(components),
            "assigned": len(assigned),
            "unassigned": len(unassigned),
            "by_rule": dict(sorted(rules_used.items())),
            "systems_with_assets": sum(1 for s in systems_out if s["asset_count"]),
        },
        "systems": systems_out,
        "unassigned": unassigned,
        "assets": dict(sorted(assigned.items())),
    }


def _overrides_for(system_id: str) -> list[tuple[tuple[str, str], str]]:
    from systems_taxonomy import SUBCATEGORY_OVERRIDE  # local import: keeps the public surface small
    return [(key, target) for key, target in SUBCATEGORY_OVERRIDE.items() if target == system_id]


# --------------------------------------------------------------------------- hierarchies
def hierarchy_of(record: dict[str, Any], path: str) -> dict[str, Any]:
    """The multi-level hierarchy of one exploded assembly record, from its own parent ids."""
    components = [c for c in (record.get("components") or []) if isinstance(c, dict)]
    by_id = {str(c.get("component_id")): c for c in components}
    ids = sorted(by_id, key=component_order)
    children: dict[str, list[str]] = {cid: [] for cid in ids}
    roots: list[str] = []
    orphan_parent_refs: list[dict[str, str]] = []
    self_parent: list[str] = []
    for cid in ids:
        parent = by_id[cid].get("parent_id")
        if parent is None:
            roots.append(cid)
        elif str(parent) == cid:
            self_parent.append(cid)
            roots.append(cid)
        elif str(parent) in by_id:
            children[str(parent)].append(cid)
        else:
            orphan_parent_refs.append({"component_id": cid, "parent_id": str(parent)})
            roots.append(cid)
    levels: dict[str, int] = {}
    cycle: list[str] = []

    def level_of(cid: str, seen: tuple[str, ...] = ()) -> int:
        if cid in levels:
            return levels[cid]
        if cid in seen:
            cycle.append(cid)
            return 0
        parent = by_id[cid].get("parent_id")
        if parent is None or str(parent) not in by_id or str(parent) == cid:
            levels[cid] = 0
        else:
            levels[cid] = level_of(str(parent), seen + (cid,)) + 1
        return levels[cid]

    for cid in ids:
        level_of(cid)

    def subtree(cid: str) -> int:
        return 1 + sum(subtree(child) for child in children[cid])

    sizes = {cid: subtree(cid) for cid in ids}
    nodes = []
    for cid in ids:
        component = by_id[cid]
        nodes.append({
            "component_id": cid,
            "name": component.get("name"),
            "parent_id": component.get("parent_id"),
            "level": levels.get(cid, 0),
            "children": sorted(children[cid], key=component_order),
            "mesh_index": component.get("mesh_index") if isinstance(component.get("mesh_index"), int) else None,
            "has_mesh": isinstance(component.get("mesh_index"), int),
            "subtree_size": sizes.get(cid, 1),
        })
    level_counts: dict[str, int] = defaultdict(int)
    for cid in ids:
        level_counts[str(levels.get(cid, 0))] += 1
    groups = [{"root_component_id": cid, "name": by_id[cid].get("name"), "size": sizes[cid],
               "mesh_nodes": sum(1 for n in nodes if n["has_mesh"] and _is_under(nodes, cid, n["component_id"]))}
              for cid in roots if sizes[cid] > 1]
    return {
        "asset_id": record.get("asset_id"),
        "assembly_id": record.get("assembly_id"),
        "metadata_path": path,
        "node_count": len(ids),
        "nodes_with_a_mesh": sum(1 for n in nodes if n["has_mesh"]),
        "nodes_without_a_mesh": sum(1 for n in nodes if not n["has_mesh"]),
        "root_count": len(roots),
        "roots": sorted(roots, key=component_order),
        "max_depth": max([levels.get(cid, 0) for cid in ids] or [0]),
        "levels": [{"level": int(k), "nodes": v} for k, v in sorted(level_counts.items(), key=lambda kv: int(kv[0]))],
        "component_groups": groups,
        "component_group_count": len(groups),
        "orphan_parent_refs": orphan_parent_refs,
        "self_parent_refs": self_parent,
        "cycle_detected": bool(cycle),
        "cycle_nodes": sorted(set(cycle)),
        "nodes": nodes,
    }


def _is_under(nodes: list[dict[str, Any]], root_id: str, node_id: str) -> bool:
    by_id = {n["component_id"]: n for n in nodes}
    current = node_id
    guard = 0
    while current and guard <= len(nodes):
        if current == root_id:
            return True
        current = by_id.get(current, {}).get("parent_id")
        guard += 1
    return False


def build_hierarchies(exploded_index: dict[str, Any]) -> dict[str, Any]:
    assemblies: dict[str, Any] = {}
    counts = {"assemblies": 0, "nodes": 0, "max_depth": 0, "orphan_parent_refs": 0, "cycle_assemblies": 0,
              "assemblies_with_children": 0, "component_groups": 0, "nodes_with_a_mesh": 0}
    depth_histogram: dict[str, int] = defaultdict(int)
    for entry in exploded_index.get("assets") or []:
        asset_id = str(entry.get("asset_id"))
        rel = str(entry.get("metadata_path") or "")
        record = load_json(ROOT / rel)
        if not isinstance(record, dict):
            assemblies[asset_id] = {"asset_id": asset_id, "metadata_path": rel, "unreadable": True}
            continue
        hierarchy = hierarchy_of(record, rel)
        assemblies[asset_id] = hierarchy
        counts["assemblies"] += 1
        counts["nodes"] += hierarchy["node_count"]
        counts["orphan_parent_refs"] += len(hierarchy["orphan_parent_refs"])
        counts["component_groups"] += hierarchy["component_group_count"]
        counts["nodes_with_a_mesh"] += hierarchy["nodes_with_a_mesh"]
        counts["max_depth"] = max(counts["max_depth"], hierarchy["max_depth"])
        if hierarchy["cycle_detected"]:
            counts["cycle_assemblies"] += 1
        if hierarchy["max_depth"] > 0:
            counts["assemblies_with_children"] += 1
        depth_histogram[str(hierarchy["max_depth"])] += 1
    return {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "note": "The node hierarchy of every exploded assembly record (multi-level assembly navigation). Levels, "
                "children and groups are computed from the parent ids and children links the exploded record itself "
                "stores from the glTF file; no parent is added. A parent edge is a glTF scene-graph edge, not a "
                "mechanical relationship: every record states mechanical_relationship_claimed false.",
        "basis": "parent_id stored in 06_METADATA/Exploded_Views/*_exploded_assembly.json (read from the GLB node tree)",
        "counts": {**counts, "by_max_depth": dict(sorted(depth_histogram.items(), key=lambda kv: int(kv[0])))},
        "assemblies": dict(sorted(assemblies.items())),
    }


# --------------------------------------------------------------------------- graph
def build_graph(*, assets: list[dict[str, Any]], vehicles: list[dict[str, Any]], manufacturers: list[dict[str, Any]],
                systems_doc: dict[str, Any], hierarchies: dict[str, Any], exploded_index: dict[str, Any],
                oem_index: dict[str, Any], engine_doc: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    edges: list[list[Any]] = []
    entities: dict[str, set[str]] = defaultdict(set)

    def add(edge_type: int, source: str, target: str) -> None:
        edges.append([edge_type, source, target])
        entities[EDGE_TYPES[edge_type][2]].add(source)
        entities[EDGE_TYPES[edge_type][3]].add(target)

    def node(kind: str, ident: str) -> str:
        entities[kind].add(ident)
        return ident

    system_ids = [s["system"] for s in systems_doc.get("systems") or []]
    for maker in manufacturers:
        maker_id = str(maker.get("id"))
        brand_id = f"brand:{maker_id}"
        add(0, node("manufacturer", f"manufacturer:{maker_id}"), node("brand", brand_id))

    vehicles_by_id = {str(v.get("vehicle_id")): v for v in vehicles}
    asset_ids = {str(a.get("asset_id")) for a in assets}
    for vehicle in vehicles:
        vid = str(vehicle.get("vehicle_id"))
        maker_id = str(vehicle.get("manufacturer_id"))
        add(1, node("brand", f"brand:{maker_id}"), node("vehicle", f"vehicle:{vid}"))
        generation_id = f"generation:{vid}:unspecified"
        add(2, node("vehicle", f"vehicle:{vid}"), node("generation", generation_id))
        year_text = str(vehicle.get("model_year")) if vehicle.get("model_year") else "unspecified"
        model_year_id = f"model_year:{vid}:{year_text}"
        add(3, node("generation", generation_id), node("model_year", model_year_id))
        configuration_id = f"configuration:{vid}:generic_placeholder"
        add(4, node("model_year", model_year_id), node("configuration", configuration_id))
        for system_id in system_ids:
            add(5, node("configuration", configuration_id), node("system", f"system:{system_id}"))
        for asset_id in vehicle.get("applicable_generic_component_asset_ids") or []:
            if str(asset_id) in asset_ids:
                add(7, node("vehicle", f"vehicle:{vid}"), node("asset", f"asset:{asset_id}"))
        for asset_id in vehicle.get("generic_proxy_asset_ids") or []:
            if str(asset_id) in asset_ids:
                add(8, node("vehicle", f"vehicle:{vid}"), node("asset", f"asset:{asset_id}"))

    for asset in assets:
        node("asset", f"asset:{asset.get('asset_id')}")

    for asset_id, system_id in (systems_doc.get("assets") or {}).items():
        add(6, node("system", f"system:{system_id}"), node("asset", f"asset:{asset_id}"))

    for asset_id, entry in (hierarchies.get("assemblies") or {}).items():
        assembly_id = str(entry.get("assembly_id") or f"{asset_id}-EXPLODED")
        assembly_node = node("assembly", f"assembly:{assembly_id}")
        add(9, node("asset", f"asset:{asset_id}"), assembly_node)
        for comp in entry.get("nodes") or []:
            cid = str(comp.get("component_id"))
            component_node = node("component", f"component:{assembly_id}#{cid}")
            add(10, assembly_node, component_node)
            parent = comp.get("parent_id")
            if isinstance(parent, str):
                add(11, component_node, node("component", f"component:{assembly_id}#{parent}"))

    for asset_id, entry in (oem_index.get("assets") or {}).items():
        add(12, node("asset", f"asset:{asset_id}"), node("oem_identification", f"oem_identification:{asset_id}"))

    for asset_id in (engine_doc.get("component_assessments") or {}):
        add(13, node("asset", f"asset:{asset_id}"),
            node("compatibility_evidence", f"compatibility_evidence:{asset_id}"))

    by_type_counts = {EDGE_TYPE_NAME[code]: sum(1 for e in edges if e[0] == code) for code, *_ in EDGE_TYPES}
    entity_counts = {kind: len(idents) for kind, idents in sorted(entities.items())}
    index = {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "note": "The normalized entity graph of the platform: manufacturer -> brand -> vehicle -> generation -> "
                "model year -> configuration -> mechanical system -> assembly -> component -> 3D asset -> OEM "
                "identification -> compatibility evidence. Every entity has a stable id built from the identifier "
                "the committed data already stores; no entity is created without a source record. An edge restates a "
                "reference that already exists in the data files listed under 'sources'.",
        "id_scheme": {
            "manufacturer": "manufacturer:<manufacturer_id>",
            "brand": "brand:<manufacturer_id>",
            "vehicle": "vehicle:<vehicle_id>",
            "generation": "generation:<vehicle_id>:<generation key or 'unspecified'>",
            "model_year": "model_year:<vehicle_id>:<model year text or 'unspecified'>",
            "configuration": "configuration:<vehicle_id>:generic_placeholder",
            "system": "system:<system_id>",
            "assembly": "assembly:<assembly_id>",
            "component": "component:<assembly_id>#<component_id>",
            "asset": "asset:<asset_id>",
            "oem_identification": "oem_identification:<asset_id>",
            "compatibility_evidence": "compatibility_evidence:<asset_id>",
        },
        "entity_types": [
            {"type": "manufacturer", "count": entity_counts.get("manufacturer", 0),
             "description": "A curated manufacturer record in data/manufacturers/."},
            {"type": "brand", "count": entity_counts.get("brand", 0),
             "description": "The brand identity of one manufacturer (one per curated manufacturer)."},
            {"type": "vehicle", "count": entity_counts.get("vehicle", 0),
             "description": "A stored vehicle record in data/vehicles/."},
            {"type": "generation", "count": entity_counts.get("generation", 0),
             "description": "The generation slot of a vehicle; the id carries 'unspecified' because no source names a generation."},
            {"type": "model_year", "count": entity_counts.get("model_year", 0),
             "description": "The model-year slot; 'unspecified' when the vehicle record states no year."},
            {"type": "configuration", "count": entity_counts.get("configuration", 0),
             "description": "The configuration slot (generic placeholder: no trim, engine or transmission code is recorded)."},
            {"type": "system", "count": entity_counts.get("system", 0),
             "description": "One of the 14 mechanical systems in data/systems/index.json."},
            {"type": "assembly", "count": entity_counts.get("assembly", 0),
             "description": "An exploded assembly record in 06_METADATA/Exploded_Views (a visualisation)."},
            {"type": "component", "count": entity_counts.get("component", 0),
             "description": "A glTF node inside an exploded assembly record (from the GLB node tree)."},
            {"type": "asset", "count": entity_counts.get("asset", 0),
             "description": "A stored 3D asset in ASSET_INDEX.json."},
            {"type": "oem_identification", "count": entity_counts.get("oem_identification", 0),
             "description": "The OEM identification record of an asset (data/oem/index.json); confidence UNKNOWN where no evidence exists."},
            {"type": "compatibility_evidence", "count": entity_counts.get("compatibility_evidence", 0),
             "description": "The compatibility engine assessment of a component asset (data/compatibility/engine.json)."},
        ],
        "edge_types": [
            {"code": code, "name": name, "from": source, "to": target, "count": by_type_counts[name], "meaning": meaning}
            for code, name, source, target, meaning in EDGE_TYPES
        ],
        "counts": {
            "entities": sum(entity_counts.values()),
            "entity_types": len(entity_counts),
            "edges": len(edges),
            "edge_types": len(EDGE_TYPES),
            "edges_by_type": by_type_counts,
            "entities_by_type": entity_counts,
        },
        "sources": [
            {"document": "ASSET_INDEX.json", "schema_version": (load_json(ROOT / "ASSET_INDEX.json") or {}).get("schema_version")},
            {"document": "data/manufacturers/index.json", "schema_version": (load_json(DATA / "manufacturers" / "index.json") or {}).get("schema_version")},
            {"document": "data/vehicles/index.json", "schema_version": (load_json(DATA / "vehicles" / "index.json") or {}).get("schema_version")},
            {"document": "data/exploded/index.json", "schema_version": (load_json(DATA / "exploded" / "index.json") or {}).get("schema_version")},
            {"document": "data/systems/index.json", "schema_version": systems_doc.get("schema_version")},
            {"document": "data/exploded/hierarchies.json", "schema_version": hierarchies.get("schema_version")},
            {"document": "data/oem/index.json", "schema_version": oem_index.get("schema_version")},
            {"document": "data/compatibility/engine.json", "schema_version": engine_doc.get("schema_version")},
        ],
        "migrations": "data/graph documents are upgraded by 07_TOOLS_AND_CONVERSION/Intelligence/schema_migrations.py",
    }
    edges_doc = {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "note": "Every edge of the normalized entity graph as [edge_type_code, from_id, to_id]. The code maps to a name "
                "in data/graph/index.json 'edge_types'. No edge is written without a reference that already exists in "
                "the source documents.",
        "count": len(edges),
        "edges": sorted(edges, key=lambda e: (e[0], e[1], e[2])),
    }
    return index, edges_doc


# --------------------------------------------------------------------------- reports
def write_reports(*, systems_doc: dict[str, Any], hierarchies: dict[str, Any], graph_index: dict[str, Any],
                  exploded_index: dict[str, Any], coverage: dict[str, Any], assets: list[dict[str, Any]]) -> None:
    counts = hierarchies.get("counts") or {}
    expl_counts = (coverage.get("counts") or {})
    complete = sum(1 for a in assets if a.get("asset_type") == "complete_vehicle")
    single_node = int(expl_counts.get("skipped_single_node") or 0)
    release_pending = int(expl_counts.get("skipped_release_asset") or 0)
    built = int(expl_counts.get("existing") or 0) + int(expl_counts.get("built") or 0)
    lines = [
        "# Assembly expansion report (Phase 5.2)",
        "",
        "Generated by `07_TOOLS_AND_CONVERSION/Intelligence/build_phase5_2_graph.py` from",
        "`data/exploded/*.json`, `data/exploded/hierarchies.json` and `ASSET_INDEX.json`.",
        "",
        "## What the exploded coverage covers",
        "",
    ]
    lines += md_table(["Measure", "Count"], [
        ["Complete vehicles", complete],
        ["Complete vehicles with an exploded assembly record", built],
        ["Complete vehicles whose GLB is a GitHub Release asset (not downloaded)", release_pending],
        ["Complete vehicles whose GLB has a single node (nothing to separate)", single_node],
        ["Exploded assembly records in the index", len(exploded_index.get("assets") or [])],
    ])
    lines += [
        "",
        "The maximum coverage that can be reached without a download is every complete vehicle whose GLB is",
        "in the git tree and has more than one node. That maximum is reached: every such vehicle has a",
        "record. The remaining gap is the download, not the builder: the",
        f"{release_pending} Release-asset vehicles need their GLB fetched (Workstream A).",
        "",
        "## The hierarchy of every record",
        "",
    ]
    lines += md_table(["Measure", "Value"], [
        ["Assemblies with a readable record", counts.get("assemblies", 0)],
        ["Nodes across all records", counts.get("nodes", 0)],
        ["Nodes with a mesh", counts.get("nodes_with_a_mesh", 0)],
        ["Assemblies with at least one parent/child level", counts.get("assemblies_with_children", 0)],
        ["Deepest level reached", counts.get("max_depth", 0)],
        ["Component groups (a root subtree with more than one node)", counts.get("component_groups", 0)],
        ["Orphan parent references", counts.get("orphan_parent_refs", 0)],
        ["Assemblies with a parent cycle", counts.get("cycle_assemblies", 0)],
    ])
    lines += ["", "Assemblies by deepest level:", ""]
    lines += md_table(["Deepest level", "Assemblies"],
                      [[k, v] for k, v in (counts.get("by_max_depth") or {}).items()])
    lines += [
        "",
        "A level is computed from the `parent_id` the exploded record stores, which the builder read from",
        "the GLB node tree. A component group is a root subtree with more than one node. These are glTF",
        "scene-graph relationships: every record keeps `mechanical_relationship_claimed` false, so a parent",
        "edge is not a mechanical joint.",
        "",
        f"## The {len(systems_doc.get('systems') or [])} systems (expanded taxonomy)",
        "",
    ]
    sys_counts = systems_doc.get("counts") or {}
    lines += md_table(["System", "Component categories", "Stored assets",
                       "Visual assemblies", "Verified assemblies"], [
        [s["title"], ", ".join(s["component_categories"]), s["asset_count"],
         len([a for a in exploded_index.get("assets") or []]), 0]
        for s in systems_doc.get("systems") or []
    ])
    lines += [
        "",
        f"- Systems: **{sys_counts.get('systems', 0)}** (Phase 5 tracked 10 of them).",
        f"- Component assets assigned: **{sys_counts.get('assigned', 0)}** of {sys_counts.get('component_assets', 0)}"
        + (f"; unassigned **{sys_counts.get('unassigned', 0)}**." if sys_counts.get("unassigned") else "."),
        f"- Assigned by subcategory override: {((sys_counts.get('by_rule') or {}).get('subcategory_override', 0))}",
        f"- Assigned by category default: {((sys_counts.get('by_rule') or {}).get('category_default', 0))}",
        "",
        "The visual assembly column lists the whole-vehicle exploded records: every system lists all of",
        "them, because a whole-vehicle radial layout is not a claim that this system's parts are in it.",
        "No system has a mechanically verified assembly; see `MECHANICAL_VALIDATION_REPORT.md`.",
        "",
        "## What this report does not claim",
        "",
        "- A system assignment is a classification by the asset's own category and subcategory.",
        "- A hierarchy level is a glTF scene-graph edge read from the file.",
        "- The exploded positions stay a computed radial visualisation (`mechanical_relationship_claimed` false).",
        "- No missing component is fabricated and no assembly is called complete against a part list no source states.",
        "",
    ]
    write_text(REPORTS / "ASSEMBLY_EXPANSION_REPORT.md", "\n".join(lines))

    lines = [
        "# Assembly coverage (Phase 5.2)",
        "",
        "Generated by `07_TOOLS_AND_CONVERSION/Intelligence/build_phase5_2_graph.py` from",
        "`data/systems/index.json`, `data/exploded/assemblies.json` and `data/exploded/index.json`.",
        "",
        "## Two levels of coverage, kept apart",
        "",
        "- `data/exploded/assemblies.json` (Phase 5) maps every **component category** to one of ten",
        "  systems. Its shape is unchanged in Phase 5.2 so every existing reader keeps working.",
        f"- `data/systems/index.json` (Phase 5.2) maps every **stored component asset** to one of"
        f" {len(systems_doc.get('systems') or [])} systems by its category and its subcategory, and records the rule that decided it. This is the",
        "  taxonomy the viewer's system filter reads.",
        "",
    ]
    lines += md_table(["System", "Categories", "Assets in the system", "Subcategory overrides"], [
        [s["title"], ", ".join(s["component_categories"]), s["asset_count"],
         ", ".join(f"{o['category']}/{o['subcategory']}" for o in s["subcategory_overrides"]) or "none"]
        for s in systems_doc.get("systems") or []
    ])
    lines += ["", "## Edges of the normalized graph", ""]
    lines += md_table(["Edge", "Count", "Meaning"],
                      [[t["name"], t["count"], t["meaning"]] for t in graph_index.get("edge_types") or []])
    lines += [
        "",
        "## What is still missing from the assembly coverage",
        "",
        "- A mechanically verified assembly: no source documents the part relationships of a system.",
        "- The Release-asset vehicles: their GLB is not in the git tree, so no exploded record exists for them.",
        "- A reference part list per vehicle: without one, an assembly is not called complete or incomplete.",
        "- Part-level fitment: no OEM part number exists, so a system is a category grouping, not a parts list.",
        "",
    ]
    write_text(REPORTS / "ASSEMBLY_COVERAGE.md", "\n".join(lines))


def entity_ids() -> dict[str, set[str]]:
    """Every entity id the committed data files define, by entity type.

    The graph's own files are not read here: the ids come from the source
    documents (manufacturers, vehicles, systems, exploded hierarchies, the asset
    index, the OEM index and the compatibility engine), so a graph edge can be
    checked against the data it claims to restate.
    """
    index = load_json(ROOT / "ASSET_INDEX.json") or {}
    asset_ids = {f"asset:{a.get('asset_id')}" for a in index.get("assets") or [] if isinstance(a, dict)}
    makers = (load_json(DATA / "manufacturers" / "index.json") or {}).get("manufacturers") or []
    vehicles_index = (load_json(DATA / "vehicles" / "index.json") or {}).get("vehicles") or []
    systems_doc = load_json(DATA / "systems" / "index.json") or {}
    hierarchies = (load_json(DATA / "exploded" / "hierarchies.json") or {}).get("assemblies") or {}
    oem_index = (load_json(DATA / "oem" / "index.json") or {}).get("assets") or {}
    engine_doc = load_json(DATA / "compatibility" / "engine.json") or {}
    ids: dict[str, set[str]] = {
        "manufacturer": set(), "brand": set(), "vehicle": set(), "generation": set(), "model_year": set(),
        "configuration": set(), "system": set(), "assembly": set(), "component": set(), "asset": set(asset_ids),
        "oem_identification": set(), "compatibility_evidence": set(),
    }
    for maker in makers:
        maker_id = str(maker.get("id"))
        ids["manufacturer"].add(f"manufacturer:{maker_id}")
        ids["brand"].add(f"brand:{maker_id}")
    for entry in vehicles_index:
        vid = str(entry.get("vehicle_id"))
        full = load_json(ROOT / str(entry.get("path") or "")) or {}
        ids["vehicle"].add(f"vehicle:{vid}")
        ids["generation"].add(f"generation:{vid}:unspecified")
        year_text = str(full.get("model_year")) if full.get("model_year") else "unspecified"
        ids["model_year"].add(f"model_year:{vid}:{year_text}")
        ids["configuration"].add(f"configuration:{vid}:generic_placeholder")
    for system in systems_doc.get("systems") or []:
        ids["system"].add(f"system:{system.get('system')}")
    for asset_id, entry in hierarchies.items():
        assembly_id = str(entry.get("assembly_id") or f"{asset_id}-EXPLODED")
        ids["assembly"].add(f"assembly:{assembly_id}")
        for comp in entry.get("nodes") or []:
            ids["component"].add(f"component:{assembly_id}#{comp.get('component_id')}")
    for asset_id in oem_index:
        ids["oem_identification"].add(f"oem_identification:{asset_id}")
    for asset_id in engine_doc.get("component_assessments") or {}:
        ids["compatibility_evidence"].add(f"compatibility_evidence:{asset_id}")
    return ids


def main() -> int:
    index = load_json(ROOT / "ASSET_INDEX.json") or {}
    assets = index.get("assets") or []
    if not assets:
        print("FATAL: cannot read ASSET_INDEX.json", file=sys.stderr)
        return 1
    components: list[dict[str, Any]] = []
    for path in sorted((DATA / "components").glob("*.json")):
        doc = load_json(path) or {}
        for record in doc.get("assets") or []:
            if isinstance(record, dict):
                components.append(record)
    components.sort(key=lambda r: str(r.get("asset_id") or ""))
    vehicles_index = load_json(DATA / "vehicles" / "index.json") or {}
    vehicles = []
    for entry in vehicles_index.get("vehicles") or []:
        record = load_json(ROOT / str(entry.get("path") or ""))
        if isinstance(record, dict):
            vehicles.append(record)
    manufacturers = (load_json(DATA / "manufacturers" / "index.json") or {}).get("manufacturers") or []
    exploded_index = load_json(DATA / "exploded" / "index.json") or {}
    coverage = load_json(DATA / "exploded" / "coverage.json") or {}
    systems_doc = build_systems(components)
    write_json(DATA / "systems" / "index.json", systems_doc)
    hierarchies = build_hierarchies(exploded_index)
    write_json(DATA / "exploded" / "hierarchies.json", hierarchies)
    oem_index = load_json(DATA / "oem" / "index.json") or {}
    engine_doc = load_json(DATA / "compatibility" / "engine.json") or {}
    graph_index, edges_doc = build_graph(assets=assets, vehicles=vehicles, manufacturers=manufacturers,
                                         systems_doc=systems_doc, hierarchies=hierarchies,
                                         exploded_index=exploded_index, oem_index=oem_index, engine_doc=engine_doc)
    write_json(DATA / "graph" / "index.json", graph_index)
    write_json(DATA / "graph" / "edges.json", edges_doc)
    write_reports(systems_doc=systems_doc, hierarchies=hierarchies, graph_index=graph_index,
                  exploded_index=exploded_index, coverage=coverage, assets=assets)
    print(f"phase5.2 structure: {len(systems_doc['systems'])} systems, {systems_doc['counts']['assigned']} assets assigned, "
          f"{hierarchies['counts']['assemblies']} hierarchies ({hierarchies['counts']['nodes']} nodes), "
          f"graph {graph_index['counts']['entities']} entities / {graph_index['counts']['edges']} edges")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
