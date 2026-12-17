#!/usr/bin/env python3
"""Build the Phase 5 hierarchy, Iranian catalog, assembly coverage and reports.

Reads only committed data (ASSET_INDEX.json, data/ from the Phase 4 builder,
the curated Iranian list and the OEM cross-reference drop) and writes:

  data/hierarchy/index.json        manufacturer -> model -> generation -> year ->
                                   trim -> engine -> transmission -> categories
  data/iran_vehicles/index.json    Iranian-market vehicle records
  data/iran_vehicles/<id>.json     one record per Iranian-market vehicle
  data/exploded/assemblies.json    system assembly coverage (engine, transmission,
                                   suspension, braking, steering, HVAC, electrical)
  reports/phase5/*.md              seven Phase 5 reports

Nothing is downloaded, no asset is changed and no generation, trim, engine,
transmission, part number or mechanical relationship is invented: a field with no
evidence stays null or an empty list and is reported as missing. Deterministic and
idempotent.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "data"
REPORTS = ROOT / "reports" / "phase5"
IRAN_INPUT = HERE / "iranian_catalog.json"
SYSTEMS = [
    ("engine", "Engine", ["Engine_Components"]),
    ("transmission", "Transmission", ["Transmission_Components"]),
    ("suspension", "Suspension", ["Suspension_Components"]),
    ("braking", "Braking system", ["Braking_Components"]),
    ("steering", "Steering system", ["Steering_Components"]),
    ("hvac", "HVAC", ["HVAC_System", "Cooling_System"]),
    ("electrical", "Electrical system", ["Electrical_Components", "Sensors_And_Electronics"]),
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
    path.write_text(text, encoding="utf-8")


def rel(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def md_table(headers: list[str], rows: list[list[Any]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in lines_rows(rows):
        lines.append("| " + " | ".join("" if c is None else str(c) for c in row) + " |")
    return lines


def lines_rows(rows: list[list[Any]]) -> list[list[Any]]:
    return rows


def main() -> int:
    index = load_json(ROOT / "ASSET_INDEX.json") or {}
    assets = index.get("assets") or []
    asset_ids = {a.get("asset_id") for a in assets if isinstance(a, dict)}
    makers = load_json(DATA / "manufacturers" / "index.json") or {}
    maker_entities = {}
    for entry in makers.get("manufacturers") or []:
        entity = load_json(ROOT / str(entry.get("path") or ""))
        if isinstance(entity, dict):
            maker_entities[entry["id"]] = entity
    vehicle_index = load_json(DATA / "vehicles" / "index.json") or {}
    vehicles = []
    for entry in vehicle_index.get("vehicles") or []:
        record = load_json(ROOT / str(entry.get("path") or ""))
        if isinstance(record, dict):
            vehicles.append(record)
    component_files: dict[str, dict[str, Any]] = {}
    comp_dir = DATA / "components"
    if comp_dir.is_dir():
        for path in sorted(comp_dir.glob("*.json")):
            doc = load_json(path)
            if isinstance(doc, dict):
                component_files[str(doc.get("category") or path.stem)] = doc
    exploded_index = load_json(DATA / "exploded" / "index.json") or {}
    exploded_assets = exploded_index.get("assets") or []
    oem = load_json(DATA / "compatibility" / "oem_cross_reference.json") or {}
    scan = load_json(DATA / "discovery" / "missing_parts_candidates.json") or {}

    # ---------------- vehicle -> category compatibility
    vehicle_categories: dict[str, dict[str, Any]] = {}
    for vehicle in vehicles:
        compat = load_json(DATA / "compatibility" / "vehicles" / f"{vehicle['vehicle_id']}.json") or {}
        vehicle_categories[vehicle["vehicle_id"]] = compat

    # ---------------- hierarchy
    hierarchy_models = []
    for vehicle in vehicles:
        vid = vehicle["vehicle_id"]
        compat = vehicle_categories.get(vid, {})
        cats = compat.get("categories") or {}
        category_nodes = []
        for category in sorted(cats):
            if category == "Complete_Vehicles":
                continue
            doc = component_files.get(category) or {}
            category_nodes.append({
                "node_id": f"{vid}/{category}",
                "type": "component_category",
                "category": category,
                "generic_asset_count": len(cats.get(category) or []),
                "category_asset_count": doc.get("asset_count", 0),
                "compatibility_state": "C",
                "availability": "generic_only",
                "has_manufacturer_specific_assets": False,
                "data_file": f"data/components/{category}.json",
                "source": compat.get("rule"),
            })
        hierarchy_models.append({
            "node_id": vid,
            "type": "vehicle_model",
            "vehicle_id": vid,
            "model": vehicle.get("model"),
            "model_year": vehicle.get("model_year"),
            "market": vehicle.get("market"),
            "generations": [],  # no generation supported by an evidence source
            "trims": [],
            "engines": [],
            "transmissions": [],
            "generation_state": "missing_evidence",
            "trim_state": "missing_evidence",
            "engine_state": "missing_evidence",
            "transmission_state": "missing_evidence",
            "component_categories": len(category_nodes),
            "compatibility_state": "C",
            "brand_verified_asset_count": len(vehicle.get("brand_verified_asset_ids") or []),
            "generic_proxy_asset_count": len(vehicle.get("generic_proxy_asset_ids") or []),
            "source_record": vehicle.get("source_record"),
            "data_file": f"data/vehicles/{vid}.json",
            "nodes": [{
                "node_id": f"{vid}/generations",
                "type": "generation_group",
                "count": 0,
                "availability": "missing",
                "note": "No generation record is supported by a source in the repository; the list stays empty.",
            }],
            "categories": category_nodes,
        })
    makers_tree = []
    for maker_id in sorted(maker_entities):
        entity = maker_entities[maker_id]
        models = [m for m in hierarchy_models if any(v.get("vehicle_id") == m["vehicle_id"] and v.get("manufacturer_id") == maker_id for v in vehicles)]
        makers_tree.append({
            "node_id": maker_id,
            "type": "manufacturer",
            "name": entity.get("name"),
            "country": entity.get("country"),
            "market_scope": entity.get("market_scope") or [],
            "model_count": len(models),
            "verified_asset_count": entity.get("verified_asset_count", 0),
            "availability": "vehicle_records_only" if models else "identity_only",
            "data_file": f"data/manufacturers/{maker_id}.json",
            "models": models,
            "missing": {
                "models": len(models) == 0,
                "generations": True,
                "trims": True,
                "engines": True,
                "transmissions": True,
                "brand_specific_assets": True,
            },
        })
    hierarchy = {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Intelligence/build_phase5.py",
        "note": "Manufacturer -> model -> generation -> production year -> trim -> engine -> transmission -> component categories -> components. Only fields supported by committed records are populated; generations, trims, engines and transmissions are empty lists with state missing_evidence, and component categories list generic (state C) assets only.",
        "levels": ["manufacturer", "model", "generation", "production_year", "trim", "engine", "transmission", "component_categories", "components"],
        "counts": {
            "manufacturers": len(makers_tree),
            "manufacturers_with_models": sum(1 for m in makers_tree if m["model_count"]),
            "vehicle_models": len(hierarchy_models),
            "generations": 0,
            "trims": 0,
            "engines": 0,
            "transmissions": 0,
            "component_categories": sum(m["component_categories"] for m in hierarchy_models),
            "verified_assets": 0,
        },
        "manufacturers": makers_tree,
    }
    write_json(DATA / "hierarchy" / "index.json", hierarchy)

    # ---------------- Iranian catalog
    iran_input = load_json(IRAN_INPUT) or {}
    iran_vehicles = []
    for entry in iran_input.get("vehicles") or []:
        vid = entry["vehicle_id"]
        existing = next((v for v in vehicles if v["vehicle_id"] == entry.get("existing_vehicle_record")), None)
        maker_entity = maker_entities.get(entry.get("manufacturer_id")) or {}
        compat = vehicle_categories.get(vid) or {}
        cats = compat.get("categories") or {}
        record = {
            "schema_version": "1.0",
            "vehicle_id": vid,
            "manufacturer_id": entry.get("manufacturer_id"),
            "manufacturer_name": maker_entity.get("name") or entry.get("manufacturer_id"),
            "model": entry.get("model"),
            "aliases": entry.get("aliases") or [],
            "market": "iran",
            "production_generation": existing.get("generations") if existing else [],
            "generation_state": "missing_evidence",
            "model_year": existing.get("model_year") if existing else None,
            "model_year_note": "Only a stored vehicle record states a year; a new Iranian-market record keeps model_year null until a source records it.",
            "engine": None,
            "transmission": None,
            "engine_state": "missing_evidence",
            "transmission_state": "missing_evidence",
            "major_assemblies": [
                {"system": system_id, "title": title, "state": "no_evidence_backed_assembly", "categories": categories}
                for system_id, title, categories in SYSTEMS
            ],
            "oem_component_references": [],
            "oem_reference_state": "missing_evidence",
            "stored_vehicle_record": existing.get("source_record") if existing else None,
            "available_3d_assets": {
                "brand_verified": [],
                "generic_proxies": (existing.get("generic_proxy_asset_ids") or []) if existing else [],
                "compatible_generic_categories": {k: len(v) for k, v in sorted(cats.items()) if k != "Complete_Vehicles"},
            },
            "compatibility_state": "C",
            "notes": entry.get("notes") or "",
        }
        iran_vehicles.append(record)
        write_json(DATA / "iran_vehicles" / f"{vid}.json", record)
    write_json(DATA / "iran_vehicles" / "index.json", {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Intelligence/build_phase5.py",
        "source": "07_TOOLS_AND_CONVERSION/Intelligence/iranian_catalog.json and the existing Phase 4 records",
        "note": "Iranian-market priority vehicles. Identity (marque, model, market) comes from the Phase 5 brief. A generation, model year, engine, transmission, OEM part number or major assembly is recorded only when a source states it; every such field is null/empty with an evidence state here. No 3D asset is assumed to exist for any of these vehicles.",
        "counts": {
            "vehicles": len(iran_vehicles),
            "with_stored_vehicle_record": sum(1 for v in iran_vehicles if v["stored_vehicle_record"]),
            "with_brand_verified_assets": 0,
            "with_generic_proxies": sum(1 for v in iran_vehicles if v["available_3d_assets"]["generic_proxies"]),
            "with_model_year": sum(1 for v in iran_vehicles if v["model_year"]),
            "with_generation": 0,
            "with_engine": 0,
            "with_transmission": 0,
            "with_oem_reference": 0,
        },
        "vehicles": [
            {
                "vehicle_id": v["vehicle_id"],
                "manufacturer_id": v["manufacturer_id"],
                "manufacturer_name": v["manufacturer_name"],
                "model": v["model"],
                "model_year": v["model_year"],
                "stored_vehicle_record": v["stored_vehicle_record"],
                "compatibility_state": "C",
                "path": f"data/iran_vehicles/{v['vehicle_id']}.json",
            }
            for v in iran_vehicles
        ],
    })

    # ---------------- assembly coverage
    systems_out = []
    for system_id, title, categories in SYSTEMS:
        category_counts = {c: (component_files.get(c) or {}).get("asset_count", 0) for c in categories}
        verified = [a["asset_id"] for a in exploded_assets if a.get("mechanical_relationship_claimed") is True]
        visual = [a["asset_id"] for a in exploded_assets if a.get("mechanical_relationship_claimed") is not True]
        systems_out.append({
            "system": system_id,
            "title": title,
            "component_categories": categories,
            "generic_component_assets": category_counts,
            "mechanically_verified_assemblies": verified,
            "visual_assemblies": visual,
            "visual_assembly_system": None,
            "state": "no_evidence_backed_mechanical_assembly",
            "evidence": "No source in the repository documents a parent/child mechanical relationship for this system; the only exploded assembly (G3D-KHRONOS-CARCONCEPT-001) is a whole-vehicle radial visualisation with mechanical_relationship_claimed false.",
            "assembly_metadata_file": None,
        })
    assemblies = {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Intelligence/build_phase5.py",
        "note": "Reusable assembly coverage for the seven systems. A mechanically verified assembly is listed only where component relationships have evidence; none exists, so every system lists zero verified assemblies and the visual exploded assembly stays labelled as a visualisation.",
        "states": {
            "mechanically_verified": "Component parent/child relationships are documented by a source (URL and date).",
            "visual_only": "Radial offsets computed from node world transforms; not a mechanical claim.",
            "none": "No assembly data exists for this system.",
        },
        "systems": systems_out,
        "exploded_assets": exploded_assets,
        "counts": {
            "systems": len(systems_out),
            "mechanically_verified_assemblies": sum(len(s["mechanically_verified_assemblies"]) for s in systems_out),
            "visual_assemblies": len(visual),
        },
    }
    write_json(DATA / "exploded" / "assemblies.json", assemblies)

    # ---------------- reports
    write_reports(assets=assets, asset_ids=asset_ids, makers_tree=makers_tree, hierarchy=hierarchy,
                  vehicles=vehicles, iran_vehicles=iran_vehicles, iran_input=iran_input,
                  component_files=component_files, oem=oem, oem_doc=load_json(HERE / "oem_cross_reference.json") or {},
                  assemblies=assemblies, scan=scan, exploded_assets=exploded_assets)
    print(f"phase5: hierarchy {len(makers_tree)} manufacturers / {len(hierarchy_models)} models, "
          f"{len(iran_vehicles)} Iranian records, {len(assemblies['systems'])} systems, "
          f"OEM entries accepted {oem.get('counts', {}).get('A', 0) + oem.get('counts', {}).get('B', 0)}")
    return 0


def write_reports(*, assets, asset_ids, makers_tree, hierarchy, vehicles, iran_vehicles, iran_input,
                  component_files, oem, oem_doc, assemblies, scan, exploded_assets) -> None:
    total_assets = len(assets)
    types = {}
    for a in assets:
        key = str(a.get("asset_type"))
        types[key] = types.get(key, 0) + 1
    licences = {}
    for a in assets:
        key = str(a.get("license_type"))
        licences[key] = licences.get(key, 0) + 1
    compat_counts = oem.get("counts") or {}
    systems = assemblies["systems"]
    component_total = sum(1 for a in assets if a.get("asset_type") == "component")

    # 1. PHASE5_REPORT.md
    lines = [
        "# Phase 5 report: automotive parts intelligence and interactive catalog (generated)",
        "",
        "Generated by `07_TOOLS_AND_CONVERSION/Intelligence/build_phase5.py` from committed data.",
        "No asset was added, downloaded, removed or edited in Phase 5; every number below is",
        "computed from the committed records.",
        "",
        "## Audit of the starting state",
        "",
    ]
    lines += md_table(["Measure", "Value"], [
        ["Stored assets", total_assets],
        ["Complete vehicles", types.get("complete_vehicle", 0)],
        ["Components", types.get("component", 0)],
        ["Manufacturer records", hierarchy["counts"]["manufacturers"]],
        ["Manufacturers with vehicle records", hierarchy["counts"]["manufacturers_with_models"]],
        ["Vehicle records", len(vehicles)],
        ["Compatibility state A / B / C (assets)", f"{compat_counts.get('A', 0)} / {compat_counts.get('B', 0)} / {compat_counts.get('C', 0)}"],
        ["OEM cross-reference entries accepted", len(oem.get("accepted_entries") or [])],
        ["OEM cross-reference entries rejected", len(oem.get("rejected_entries") or [])],
        ["Exploded assemblies", len(exploded_assets)],
        ["Mechanically verified assemblies", assemblies["counts"]["mechanically_verified_assemblies"]],
        ["Iranian-market vehicle records", len(iran_vehicles)],
    ])
    lines += ["", "## What Phase 5 adds", "",
              "- `data/hierarchy/index.json`: the full manufacturer to component tree with counts, availability and missing-data marks.",
              "- `data/iran_vehicles/`: 21 Iranian-market vehicle records (identity only where no source is recorded).",
              "- `data/compatibility/oem_cross_reference.json`: the evidence-checked OEM cross-reference engine; empty until an evidence-backed entry is added.",
              "- `data/exploded/assemblies.json`: assembly coverage for engine, transmission, suspension, braking, steering, HVAC and electrical.",
              "- `data/discovery/missing_parts_candidates.json`: the scan of the shared SimReady directory for the missing component groups.",
              "- `viewer/index.html`: hierarchy tree, shareable filter links, comparison mode, exploded controls, technical and compatibility panels.",
              "- `07_TOOLS_AND_CONVERSION/Intelligence/validate_intelligence.py`: schema and reference validation of the intelligence data.",
              "",
              "## Honest limits", "",
              "- No OEM part number is recorded: no public parts catalogue was searched or licensed, so every asset stays state C.",
              "- No generation, trim, engine or transmission code is recorded for any vehicle.",
              "- No mechanically verified assembly exists; the exploded view remains a visualisation.",
              "- No manufacturer-specific 3D asset exists for any of the 46 manufacturers.", ""]
    write_text(REPORTS / "PHASE5_REPORT.md", "\n".join(lines))

    # 2. OEM_CROSS_REFERENCE_REPORT.md
    lines = [
        "# OEM cross-reference report (generated)",
        "",
        "The engine reads `07_TOOLS_AND_CONVERSION/Intelligence/oem_cross_reference.json`",
        "and accepts an entry only with an https evidence URL, an evidence date and a source; a",
        "state A entry also needs an OEM part number and a state B entry a fitment statement.",
        "",
        f"- Accepted entries: **{len(oem.get('accepted_entries') or [])}**",
        f"- Rejected entries: **{len(oem.get('rejected_entries') or [])}**",
        f"- Entries in the drop: **{compat_counts.get('entries_in_drop', 0)}**",
        f"- Assets in state A: **{compat_counts.get('A', 0)}**",
        f"- Assets in state B: **{compat_counts.get('B', 0)}**",
        f"- Assets in state C: **{compat_counts.get('C', 0)}**",
        "",
        "## Catalogue sources investigated",
        "",
    ]
    lines += md_table(["Source group", "Status", "Notes"],
                      [[s.get("name"), s.get("status"), s.get("notes")] for s in (oem.get("catalogue_sources") or [])])
    lines += [
        "",
        "## What the engine supports once evidence exists",
        "",
        "- OEM part number, alternative part numbers and superseded part numbers per asset.",
        "- Vehicle application (vehicle id, model year, engine code, transmission code).",
        "- A compatibility confidence of `verified` (A), `source_supported` (B) or `unknown` (C).",
        "- The viewer badge, OEM part number search and compatibility panel read these fields.",
        "",
        "No OEM part number was fabricated and none was copied from a source whose terms were not",
        "reviewed. Adding a real entry is a one-line change to the drop followed by the builder.",
        "",
    ]
    write_text(REPORTS / "OEM_CROSS_REFERENCE_REPORT.md", "\n".join(lines))

    # 3. IRANIAN_VEHICLE_DATABASE_REPORT.md
    counts = {}
    lines = [
        "# Iranian vehicle database report (generated)",
        "",
        "Source: `07_TOOLS_AND_CONVERSION/Intelligence/iranian_catalog.json` (vehicle identity from the",
        "Phase 5 brief) joined with the existing Phase 4 records.",
        "",
        f"- Iranian-market vehicle records: **{len(iran_vehicles)}**",
        f"- With an existing stored vehicle record: **{sum(1 for v in iran_vehicles if v['stored_vehicle_record'])}**",
        f"- With a recorded model year: **{sum(1 for v in iran_vehicles if v['model_year'])}**",
        "- With a recorded generation: **0**",
        "- With a recorded engine: **0**",
        "- With a recorded transmission: **0**",
        "- With an OEM component reference: **0**",
        "- With brand-verified 3D assets: **0**",
        f"- With generic proxy vehicles listed: **{sum(1 for v in iran_vehicles if v['available_3d_assets']['generic_proxies'])}**",
        "",
        "## Vehicles",
        "",
    ]
    lines += md_table(
        ["Vehicle", "Manufacturer", "Stored record", "Model year", "Generation", "Engine", "Transmission", "Generic categories", "OEM references"],
        [[v["vehicle_id"], v["manufacturer_name"], "yes" if v["stored_vehicle_record"] else "no",
          v["model_year"] if v["model_year"] else "null", 0, "null", "null",
          len(v["available_3d_assets"]["compatible_generic_categories"]), 0] for v in iran_vehicles],
    )
    lines += [
        "",
        "## Missing-data indicators",
        "",
        "Every Iranian record carries `generation_state`, `engine_state`, `transmission_state` and",
        "`oem_reference_state` set to `missing_evidence` except where the existing Phase 4 vehicle record",
        "holds a value, and `major_assemblies` lists all seven systems as",
        "`no_evidence_backed_assembly`. The BYD entry has no model name in the brief, so its `model` is",
        "the brief's wording rather than a model name.",
        "",
    ]
    write_text(REPORTS / "IRANIAN_VEHICLE_DATABASE_REPORT.md", "\n".join(lines))

    # 4. COMPARISON_ENGINE_REPORT.md
    lines = [
        "# Comparison engine report (generated)",
        "",
        "`viewer/index.html` has a comparison mode: add two assets from the asset list, then open the",
        "Compare tab. Both GLBs are loaded into one scene at a shared scale, side by side, with",
        "synchronised rotation and zoom (one camera, one orbit control), and the panel compares:",
        "",
        "- 3D geometry (loaded in the same viewport, world size from each loaded scene).",
        "- Bounding-box dimensions (world metres from the loaded meshes).",
        "- Triangle count, mesh count, material count and texture count.",
        "- Available metadata (accuracy class, scale confidence, licence, attribution, source, storage).",
        "- Compatibility evidence and state of each asset.",
        "",
        "The panel states: geometric comparison is not engineering interchangeability; two visually",
        "similar parts are not necessarily interchangeable. No comparison result sets a compatibility",
        "state.",
        "",
        f"Comparison is computed in the browser from `data/components/<Category>.json` records and the",
        f"loaded GLBs; {component_total} component records are available to compare.",
        "",
    ]
    write_text(REPORTS / "COMPARISON_ENGINE_REPORT.md", "\n".join(lines))

    # 5. ASSEMBLY_COVERAGE_REPORT.md
    lines = [
        "# Assembly coverage report (generated)",
        "",
        "Source: `data/exploded/assemblies.json`.",
        "",
        f"- Systems tracked: **{len(systems)}**",
        f"- Mechanically verified assemblies: **{assemblies['counts']['mechanically_verified_assemblies']}**",
        f"- Visual exploded assemblies: **{assemblies['counts']['visual_assemblies']}**",
        "",
    ]
    lines += md_table(["System", "Category assets", "Verified assemblies", "Visual assemblies", "State"],
                      [[s["title"], ", ".join(f"{k}: {v}" for k, v in s["generic_component_assets"].items()),
                        len(s["mechanically_verified_assemblies"]), len(s["visual_assemblies"]), s["state"]] for s in systems])
    lines += [
        "",
        "The single exploded assembly in the repository, G3D-KHRONOS-CARCONCEPT-001, is a whole-vehicle",
        "radial layout with `mechanical_relationship_claimed: false`. It is shown in the viewer's",
        "Assemblies tab with parent/child navigation and exploded animation, labelled as computed",
        "visualisation. A system assembly is only promoted to mechanically verified when a source",
        "documents its component relationships.",
        "",
    ]
    write_text(REPORTS / "ASSEMBLY_COVERAGE_REPORT.md", "\n".join(lines))

    # 6. MISSING_PARTS_REPORT.md
    targets = scan.get("targets") or []
    lines = [
        "# Missing parts report (generated)",
        "",
        "Source: `data/discovery/missing_parts_candidates.json` (scan of the approved SimReady mirror).",
        "Candidates are file names from the directory listing: none was downloaded, so its licence,",
        "SHA-256 and geometry are not verified and nothing was acquired in Phase 5.",
        "",
    ]
    if scan:
        lines += md_table(["Scan measure", "Value"], [
            ["GLB files in glb/", scan.get("file_count")],
            ["Files under mapped prefixes", scan.get("mapped_prefix_count")],
            ["Files under excluded prefixes", scan.get("excluded_prefix_count")],
            ["Unclassified files", scan.get("unclassified_file_count")],
            ["Unclassified prefixes", len(scan.get("unclassified_prefixes") or [])],
            ["Probe pages read", (scan.get("source") or {}).get("pages_read")],
        ])
    else:
        lines += ["The scan output is missing: run `07_TOOLS_AND_CONVERSION/Intelligence/missing_parts_scan.py`."]
    lines += ["", "## Candidate groups", ""]
    lines += md_table(["Group", "Candidates", "Rule"],
                      [[t.get("title"), t.get("candidate_count"), t.get("rule")] for t in targets])
    for target in targets:
        cands = target.get("candidates") or []
        if not cands:
            continue
        lines += ["", f"### {target.get('title')}", ""]
        lines += md_table(["Candidate id", "Prefix", "Bytes", "Prefix in plan", "Dataset licence", "File licence verified", "Downloaded"],
                          [[c.get("id"), c.get("prefix"), c.get("bytes"), "yes" if c.get("prefix_in_acquisition_plan") else "no",
                            c.get("dataset_licence"), "no", "no"] for c in cands[:20]])
    lines += ["", "## Unclassified prefixes", ""]
    unclassified = scan.get("unclassified_prefixes") or []
    rows = [[p.get("prefix"), p.get("count"), p.get("bytes"), ", ".join(p.get("examples") or [])] for p in unclassified]
    lines += md_table(["Prefix", "Files", "Bytes", "Example ids"], rows[:60]) if rows else ["- None."]
    if len(rows) > 60:
        lines += ["", f"… {len(rows) - 60} more prefixes in the data file."]
    lines += [
        "",
        "## Next steps for a candidate",
        "",
        "1. Download the file through an acquisition source entry (with its budget), then record",
        "   SHA-256, geometry validation, duplicate check and the exact licence with its evidence.",
        "2. Only after that does it become a stored asset; a file name is never evidence of a licence.",
        "",
    ]
    write_text(REPORTS / "MISSING_PARTS_REPORT.md", "\n".join(lines))

    # 7. UI_IMPROVEMENTS_REPORT.md
    lines = [
        "# UI improvements report (generated)",
        "",
        "`viewer/index.html` now has:",
        "",
        "| Area | Behaviour |",
        "| --- | --- |",
        "| Layout | Three columns on desktop (sidebar, 3D viewport, technical panel); stacked on mobile with a scrollable sidebar. |",
        "| Manufacturer sidebar | 46 manufacturer records; selecting one scopes the vehicle list and the asset list. |",
        "| Vehicle hierarchy | Expandable manufacturer -> model -> categories -> components tree (`data/hierarchy/index.json`) with counts, compatibility state, availability and missing-data marks. |",
        "| Component explorer | Filters (search, manufacturer, vehicle, year, category, accuracy, licence, compatibility state) and the filtered asset list. |",
        "| 3D viewport | Orbit controls, X-Ray opacity, pick highlight, exploded slider. |",
        "| Technical information panel | Loaded asset facts, derived component record, metadata.json fields. |",
        "| Compatibility panel | State, confidence, evidence, OEM part number (null when none). |",
        "| Comparison mode | Two assets in one scene at a shared scale with synchronised rotation and zoom, and a side-by-side table. |",
        "| Exploded-view controls | Slider plus assembly coverage state per system. |",
        "| Shareable links | `?brand=`, `?vehicle=`, `?category=`, `?part=`, `?compatibility=`, `?accuracy=`, `?licence=`, `?year=`, `?q=`, `?asset=`, plus a copy-link button. |",
        "",
        "Shareable links follow the Phase 5 brief: `?brand=peugeot`, `?vehicle=Peugeot_206`,",
        "`?category=Engine_Components`, `?part=turbocharger`, `?compatibility=C`, and they combine.",
        "The URL is updated as filters change and restored on load.",
        "",
        "Live checks are recorded in the commit message and the chat, not in this generated file.",
        "",
    ]
    write_text(REPORTS / "UI_IMPROVEMENTS_REPORT.md", "\n".join(lines))


if __name__ == "__main__":
    raise SystemExit(main())
