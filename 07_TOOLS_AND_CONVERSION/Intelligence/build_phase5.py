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
import re
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "data"
REPORTS = ROOT / "reports" / "phase5"
IRAN_INPUT = HERE / "iranian_catalog.json"
# The vehicle systems the assembly coverage is organised into. Every category the
# repository holds is in exactly one system; a system lists the generic (state C)
# component assets of its categories. It is not a claim that the parts assemble:
# no source documents a parent/child mechanical relationship, so no system has a
# mechanically verified assembly.
SYSTEMS = [
    ("engine", "Engine", ["Engine_Components"]),
    ("transmission", "Transmission", ["Transmission_Components"]),
    ("suspension", "Suspension", ["Suspension_Components"]),
    ("steering", "Steering", ["Steering_Components"]),
    ("chassis", "Chassis", ["Chassis_Components"]),
    ("braking", "Braking system", ["Braking_Components"]),
    ("cooling", "Cooling", ["Cooling_System"]),
    ("electrical", "Electrical system", ["Electrical_Components", "Sensors_And_Electronics"]),
    ("body", "Body", ["Exterior_Components", "Interior_Components", "Wheels_And_Tires"]),
    ("hvac", "HVAC", ["HVAC_System"]),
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
    compat_index = load_json(DATA / "compatibility" / "index.json") or {}
    acq = load_json(ROOT / "06_METADATA" / "Acquisition" / "acquisition_report.json") or {}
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
        "note": "Reusable assembly coverage for every vehicle system the repository tracks (engine, transmission, suspension, steering, chassis, braking, cooling, electrical, body and HVAC). A mechanically verified assembly is listed only where component relationships have evidence; none exists, so every system lists zero verified assemblies and the visual exploded assembly stays labelled as a visualisation.",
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

    # ---------------- per-vehicle system coverage
    # What generic (state C) component assets each vehicle record can show, system
    # by system. It is a coverage count, not a claim of fitment or of a complete
    # or mechanically verified assembly.
    system_categories = {system_id: categories for system_id, _title, categories in SYSTEMS}
    vehicle_coverage = []
    for vehicle in vehicles:
        vid = vehicle["vehicle_id"]
        compat = vehicle_categories.get(vid) or {}
        cats = compat.get("categories") or {}
        systems_for_vehicle = []
        for system_id, title, _categories in SYSTEMS:
            available = {}
            for category in system_categories[system_id]:
                if category in cats:
                    available[category] = len(cats.get(category) or [])
            systems_for_vehicle.append({
                "system": system_id,
                "title": title,
                "categories_listed_for_this_vehicle": sorted(available),
                "generic_asset_count": sum(available.values()),
                "state": "generic_assets_by_category" if sum(available.values()) else "no_generic_asset",
                "fitment_claimed": False,
                "mechanical_assembly_claimed": False,
            })
        vehicle_coverage.append({
            "vehicle_id": vid,
            "manufacturer_id": vehicle.get("manufacturer_id"),
            "model": vehicle.get("model"),
            "model_year": vehicle.get("model_year"),
            "systems": systems_for_vehicle,
            "systems_with_generic_assets": sum(1 for s in systems_for_vehicle
                                               if s["generic_asset_count"]),
            "systems_without_any_asset": [s["system"] for s in systems_for_vehicle
                                           if not s["generic_asset_count"]],
            "brand_verified_asset_count": len(vehicle.get("brand_verified_asset_ids") or []),
            "compatibility_state": "C",
            "note": "Coverage only: these are the generic (state C) assets the vehicle record lists by "
                    "component category. No fitment, OEM part number or mechanical assembly is claimed.",
        })
    write_json(DATA / "exploded" / "vehicle_coverage.json", {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Intelligence/build_phase5.py",
        "note": "Per-vehicle system coverage: how many generic (state C) component assets each vehicle "
                "record can show in each system. A vehicle is not claimed to have sufficient coverage, "
                "and no assembly is claimed to be complete or mechanically verified.",
        "counts": {
            "vehicles": len(vehicle_coverage),
            "systems_per_vehicle": len(SYSTEMS),
            "vehicles_with_any_generic_asset": sum(1 for v in vehicle_coverage
                                                    if v["systems_with_generic_assets"]),
            "vehicles_with_brand_verified_assets": sum(1 for v in vehicle_coverage
                                                       if v["brand_verified_asset_count"]),
        },
        "vehicles": vehicle_coverage,
    })

    # ---------------- reports
    write_reports(assets=assets, asset_ids=asset_ids, makers_tree=makers_tree, hierarchy=hierarchy,
                  vehicles=vehicles, iran_vehicles=iran_vehicles, iran_input=iran_input,
                  component_files=component_files, oem=oem, oem_doc=load_json(HERE / "oem_cross_reference.json") or {},
                  assemblies=assemblies, scan=scan, exploded_assets=exploded_assets,
                  acq=acq, compat_index=compat_index)
    write_nvidia_reports(assets=assets, hierarchy=hierarchy, vehicles=vehicles,
                         iran_vehicles=iran_vehicles, component_files=component_files,
                         oem=oem, assemblies=assemblies, scan=scan, exploded_assets=exploded_assets)
    print(f"phase5: hierarchy {len(makers_tree)} manufacturers / {len(hierarchy_models)} models, "
          f"{len(iran_vehicles)} Iranian records, {len(assemblies['systems'])} systems, "
          f"OEM entries accepted {oem.get('counts', {}).get('A', 0) + oem.get('counts', {}).get('B', 0)}")
    return 0


def write_reports(*, assets, asset_ids, makers_tree, hierarchy, vehicles, iran_vehicles, iran_input,
                  component_files, oem, oem_doc, assemblies, scan, exploded_assets, acq=None, compat_index=None) -> None:
    acq = acq or {}
    compat_index = compat_index or {}
    runs = [r for r in (acq.get("runs") or []) if isinstance(r, dict)]
    latest = max(runs, key=lambda r: str(r.get("run_id") or "")) if runs else {}
    latest_totals = latest.get("totals") or {}
    asset_states = compat_index.get("counts") or {}
    ncls = load_json(DATA / "discovery" / "nvidia_classification.json") or {}
    ncls_totals = ncls.get("totals") or {}
    ncls_summary = (f"{ncls.get('file_count', 0)} files · automotive {ncls_totals.get('automotive', 0)} · "
                    f"related {ncls_totals.get('related', 0)} · unrelated {ncls_totals.get('unrelated', 0)} "
                    "(name-based triage only, nothing inspected)")
    vpic_count = len((load_json(DATA / "compatibility" / "vehicle_reference_evidence.json") or {}).get("records") or [])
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
    # The state counts cover every asset, so they come from the compatibility
    # index (written by build_intelligence.py, read as asset_states above), not
    # from the OEM drop's own counts, which only count the drop's entries.
    systems = assemblies["systems"]
    component_total = sum(1 for a in assets if a.get("asset_type") == "component")

    # 1. PHASE5_REPORT.md
    lines = [
        "# Phase 5 report: automotive parts intelligence and interactive catalog (generated)",
        "",
        "Generated by `07_TOOLS_AND_CONVERSION/Intelligence/build_phase5.py` from committed data.",
        "Every number below is computed from the committed records. Assets are only ever added by the",
        "acquisition workflow (`acquire.yml`), which downloads, validates, writes metadata and commits;",
        "this phase added two SimReady acquisition sources (whole assemblies and workshop service parts)",
        "and the parity checks that go with them.",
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
        ["Compatibility state A / B / C (assets)", f"{asset_states.get('A', 0)} / {asset_states.get('B', 0)} / {asset_states.get('C', 0)}"],
        ["OEM cross-reference entries accepted", len(oem.get("accepted_entries") or [])],
        ["OEM cross-reference entries rejected", len(oem.get("rejected_entries") or [])],
        ["Exploded assemblies", len(exploded_assets)],
        ["Mechanically verified assemblies", assemblies["counts"]["mechanically_verified_assemblies"]],
        ["Iranian-market vehicle records", len(iran_vehicles)],
    ])
    lines += ["", "Latest acquisition run (`06_METADATA/Acquisition/acquisition_report.json`)", ""]
    lines += md_table(["Field", "Value"], [
        ["run_id", latest.get("run_id")],
        ["assets_discovered", latest_totals.get("assets_discovered")],
        ["assets_downloaded", latest_totals.get("assets_downloaded")],
        ["assets_validated", latest_totals.get("assets_validated")],
        ["assets_rejected", latest_totals.get("assets_rejected")],
        ["assets_duplicate_skipped", latest_totals.get("assets_duplicate_skipped")],
        ["assets_failed_download", latest_totals.get("assets_failed_download")],
        ["previews_saved", latest_totals.get("previews_saved")],
    ])
    lines += ["", "## What Phase 5 adds", "",
              "- `data/hierarchy/index.json`: the full manufacturer to component tree with counts, availability and missing-data marks.",
              "- `data/iran_vehicles/`: 21 Iranian-market vehicle records (identity only where no source is recorded).",
              "- `data/compatibility/oem_cross_reference.json`: the evidence-checked OEM cross-reference engine; empty until an evidence-backed entry is added.",
              "- `data/exploded/assemblies.json`: assembly coverage for engine, transmission, suspension, braking, steering, HVAC and electrical.",
              "- `data/discovery/missing_parts_candidates.json`: the scan of the shared SimReady directory for the missing component groups.",
              "- `viewer/index.html`: hierarchy tree, shareable filter links, comparison mode, exploded controls, technical and compatibility panels.",
              "- `07_TOOLS_AND_CONVERSION/Intelligence/validate_intelligence.py`: schema and reference validation of the intelligence data.",
              "- Two SimReady acquisition sources in `acquisition_plan.json` (`nvidia-simready-assemblies` for the V6/V8/electric engine assemblies, gaskets, wheel+tyre assemblies and the assembled car frame; `nvidia-simready-service-parts` for the factory bolts/nuts, brackets, screw, engine and cabin filters, belts, oil seals, blade fuses, bulbs and coolant/fuel hoses), with per-file `id_map` support in `acquire_assets.py` so only named service parts are taken from the 77-file `consumable_` prefix.",
              "- `07_TOOLS_AND_CONVERSION/Intelligence/nvidia_sources.json`: the NVIDIA source audit (what was inspected, each source's own licence evidence, and why USDCraft-Daily-10K, the gated SimReady Central library, AllSides, NuRec and the AV sensor datasets were not acquired).",
              "",
              "## Honest limits", "",
              f"- NVIDIA SimReady name-based classification: {ncls_summary}",
              "- Iranian-market vehicles queried against the public NHTSA vPIC API: " + str(vpic_count) + "; a listed model/year confirms the vehicle identity only and no OEM part number, so assets stay state C.",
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
        f"- Assets in state A: **{asset_states.get('A', 0)}**",
        f"- Assets in state B: **{asset_states.get('B', 0)}**",
        f"- Assets in state C: **{asset_states.get('C', 0)}**",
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
        "holds a value, and `major_assemblies` lists every system as",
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

    # 5. ASSEMBLY_COVERAGE_REPORT.md is written by write_assembly_report below, which
    #    owns that file so a single generator produces it.

    # 6. MISSING_PARTS_REPORT.md
    targets = scan.get("targets") or []
    lines = [
        "# Missing parts report (generated)",
        "",
        "Source: `data/discovery/missing_parts_candidates.json` (scan of the approved SimReady mirror).",
        "Candidates are file names from the directory listing that are not stored in the repository:",
        "none of them was downloaded, so its licence, SHA-256 and geometry are not verified, and no",
        "file is acquired by this report.",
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


# --------------------------------------------------------------------------- NVIDIA reports
NVIDIA_SOURCES = HERE / "nvidia_sources.json"
ACQ_REPORT = ROOT / "06_METADATA" / "Acquisition" / "acquisition_report.json"
ASSET_INDEX = ROOT / "ASSET_INDEX.json"

# Which acquisition source id each stored asset came from, by asset-id prefix.
SOURCE_OF_PREFIX = {
    "G3D-KAYQUER-CARPARTS": "kayquer-car-parts",
    "G3D-KAYQUER-WHEELS": "kayquer-wheels-tires",
    "G3D-KAYQUER-RALLY": "kayquer-rally-cars",
    "G3D-MINT-COMP": "mint-car-parts",
    "G3D-MINT-VEH": "mint-cars-catalog",
    "G3D-MINT-GEN": "mint-originals",
    "G3D-SIMREADY": "nvidia-simready",
    "G3D-VINISH": "vinish-car-parts",
    "G3D-KHRONOS": "khronos-sample-assets",
}


def simready_group(asset: dict) -> str | None:
    """The SimReady directory prefix of a stored NVIDIA asset.

    The prefix is the source file name's word before its first underscore, which
    is how the dataset's directory listing groups its files and how the plan's
    prefix map is keyed. The name comes from the asset's own metadata.json
    (`original_filename`); deriving it from the asset id would lose an
    underscore, because the id replaces every separator with a dash, so
    `engine_gasket_head_b01` and an `engine_...` name would both read as
    `engine`. Only an asset with no recorded original filename falls back to
    the id.
    """
    name = str(metadata_of(asset).get("original_filename") or "")
    if not name:
        asset_id = str(asset.get("asset_id") or "")
        head = "G3D-SIMREADY-"
        if not asset_id.startswith(head):
            return None
        parts = asset_id[len(head):].split("-")
        if len(parts) > 1 and re.fullmatch(r"[A-Z]\d{2}", parts[-1]):
            parts = parts[:-1]
        name = parts[0] if parts else ""
    tokens = Path(name).stem.lower().split("_")
    return tokens[0] if tokens and tokens[0] else None


def prefix_mapped_by(key: str, mapped_prefixes: set[str]) -> bool:
    """True when the plan's prefix_map reaches files under this directory prefix.

    A prefix_map key is a file-name prefix, while the dataset's directory prefix
    is the file name's first word: `engine_gasket_head_b01` sits under the
    directory prefix `engine`. So a prefix is reached when the plan maps it
    exactly or maps a longer prefix that starts with it.
    """
    low = key.lower()
    if low in mapped_prefixes:
        return True
    return any(m.startswith(low) for m in mapped_prefixes)


def mapped_label(key: str, facts: dict) -> str:
    """How the Phase 5 plan reaches a SimReady directory prefix.

    A prefix in a prefix_map is taken whole; a prefix reached only through
    id_map has named files taken while the rest of the prefix is left alone.
    """
    if prefix_mapped_by(key, facts["mapped_prefixes"]):
        return "mapped by prefix"
    if key in facts["mapped_by_name"]:
        return "named files only"
    return "not mapped"


# attribution_required is stated in each asset's metadata.json. The index carries
# it only once validate_repo.py --write has rebuilt it, and build_phase5 runs
# before that, so it is read from the metadata file (cached) when the index
# entry does not have it.
_META_CACHE: dict[str, dict] = {}


def metadata_of(asset: dict) -> dict:
    """The asset's own metadata.json, cached by path (empty when unreadable)."""
    path = str(asset.get("metadata_path") or "")
    if not path:
        return {}
    if path not in _META_CACHE:
        meta = load_json(ROOT / path)
        _META_CACHE[path] = meta if isinstance(meta, dict) else {}
    return _META_CACHE[path]


def attribution_required_of(asset: dict) -> bool:
    value = asset.get("attribution_required")
    if isinstance(value, bool):
        return value
    meta = metadata_of(asset)
    if isinstance(meta.get("attribution_required"), bool):
        return meta["attribution_required"]
    return str(asset.get("license_type")) in {"CC-BY-4.0", "CC-BY-SA-4.0"}


def attribution_text_of(asset: dict) -> str:
    return str(metadata_of(asset).get("attribution_text") or "")


def author_of(asset: dict) -> str:
    return str(metadata_of(asset).get("author") or "")


def source_of(asset_id: str) -> str:
    for prefix, name in SOURCE_OF_PREFIX.items():
        if asset_id.startswith(prefix):
            return name
    return "other"


def write_nvidia_reports(*, assets, hierarchy, vehicles, iran_vehicles, component_files,
                         oem, assemblies, scan, exploded_assets) -> None:
    """Write the NVIDIA discovery, inventory, licence, asset, conversion and master reports."""
    nvidia = load_json(NVIDIA_SOURCES) or {}
    sources = nvidia.get("sources") or []
    index = load_json(ASSET_INDEX) or {}
    summary = index.get("summary") or {}
    acq = load_json(ACQ_REPORT) or {}
    runs = sorted((r for r in (acq.get("runs") or []) if isinstance(r, dict)),
                  key=lambda r: str(r.get("run_id") or ""))
    latest = runs[-1] if runs else {}
    latest_totals = latest.get("totals") or {}

    # The plan's own source list, so a mapped prefix is read from the file that maps it.
    plan = load_json(ROOT / "07_TOOLS_AND_CONVERSION" / "Acquisition" / "acquisition_plan.json") or {}
    plan_sources = {s.get("id"): s for s in (plan.get("sources") or []) if isinstance(s, dict)}
    mapped_prefixes: set[str] = set()
    id_mapped: set[str] = set()
    for source in plan_sources.values():
        for key in (source.get("prefix_map") or {}):
            mapped_prefixes.add(str(key).rstrip("_").lower())
        for key in (source.get("id_map") or {}):
            id_mapped.add(str(key))

    # Per-SimReady-prefix asset counts, and the SimReady files the mirror lists.
    # A prefix mapped through its files one by one (id_map) is still "reached by the
    # plan" for the display table, but the file count below must only credit the
    # files the plan actually names, never a whole prefix.
    mapped_by_name: set[str] = {str(ident).split("_")[0].lower() for ident in id_mapped}
    stored_by_group: dict[str, int] = {}
    for asset in assets:
        if source_of(str(asset.get("asset_id") or "")) != "nvidia-simready":
            continue
        group = simready_group(asset)
        if group:
            stored_by_group[group] = stored_by_group.get(group, 0) + 1

    simready_source = next((s for s in sources if s.get("id") == "nvidia-simready-assets"), {})
    prefix_files: dict[str, int] = dict(simready_source.get("automotive_prefixes") or {})
    prefix_files.update(simready_source.get("service_part_prefixes") or {})
    automotive_files = sum(int(v or 0) for v in prefix_files.values())
    mapped_automotive = sum(int(v or 0) for k, v in prefix_files.items()
                            if prefix_mapped_by(k.rstrip("_").lower(), mapped_prefixes))

    # The acquisition runs that actually acquired NVIDIA assets. Two things say
    # an asset came from this phase: a run recorded its id in
    # `validated_asset_ids`, or its metadata names a source the Phase 5 plan
    # added (`phase_added: phase5`), which did not exist before. Nothing is
    # guessed from an acquisition date, which several runs share.
    phase5_sources = {str(s.get("id")) for s in plan_sources.values() if s.get("phase_added") == "phase5"}
    new_ids: list[str] = []
    for run in runs:
        for source in run.get("sources") or []:
            for asset_id in source.get("validated_asset_ids") or []:
                if asset_id not in new_ids:
                    new_ids.append(str(asset_id))
    if phase5_sources:
        for asset in assets:
            asset_id = str(asset.get("asset_id") or "")
            if asset_id and asset_id not in new_ids:
                if str(metadata_of(asset).get("acquisition_source_id") or "") in phase5_sources:
                    new_ids.append(asset_id)
    new_ids.sort()

    total_assets = summary.get("total_assets", len(assets))
    baseline_total = total_assets - len(new_ids)
    by_category = {}
    for asset in assets:
        key = str(asset.get("component_category"))
        by_category[key] = by_category.get(key, 0) + 1
    new_by_category: dict[str, int] = {}
    for asset_id in new_ids:
        asset = next((a for a in assets if a.get("asset_id") == asset_id), None)
        if asset:
            key = str(asset.get("component_category"))
            new_by_category[key] = new_by_category.get(key, 0) + 1

    cc0 = sum(1 for a in assets if str(a.get("license_type")) == "CC0-1.0")
    attribution_assets = sum(1 for a in assets if attribution_required_of(a))
    unclassified = [p for p in (scan.get("unclassified_prefixes") or []) if isinstance(p, dict)]
    central = next((s for s in sources if s.get("id") == "nvidia-simready-central-library"), {})

    facts = {
        "baseline_total": baseline_total,
        "nvidia_candidates": automotive_files,
        "mapped_automotive_files": mapped_automotive,
        "automotive_files": automotive_files,
        "simready_prefix_file_counts": prefix_files,
        "simready_stored_by_group": stored_by_group,
        "mapped_prefixes": mapped_prefixes,
        "mapped_by_name": mapped_by_name,
        "id_mapped_files": len(id_mapped),
        "new_asset_ids": new_ids,
        "category_delta": new_by_category,
        "component_assets": summary.get("by_asset_type", {}).get("component", 0),
        "attribution_assets": attribution_assets,
        "cc0_assets": cc0,
        "simready_central_submissions": central.get("reviewed_submission_count", "unavailable"),
        "unclassified_prefixes": unclassified,
    }

    write_discovery_report(nvidia, facts)
    write_inventory_report(nvidia, facts)
    write_licence_report(nvidia, facts, assets)
    write_nvidia_asset_report(nvidia, facts, assets)
    write_usd_report(nvidia, assets)
    write_master_report(nvidia, facts, assets, vehicles, iran_vehicles, oem, assemblies, latest)
    write_acquisition_report(facts, runs, latest, latest_totals, assets)
    write_assembly_report(assemblies, exploded_assets)
    write_missing_assets_report(facts, scan, component_files)
    write_viewer_comparison_report(assets)
    write_attribution_file(assets)


def write_discovery_report(nvidia: dict, facts: dict) -> None:
    sources = nvidia.get("sources") or []
    lines = [
        "# NVIDIA source discovery",
        "",
        "Every NVIDIA source investigated for Phase 5: what it publishes, its licence, and the decision",
        "taken. A source is listed with a file count only where its file listing was read; a licence is",
        "quoted from the source's own licence file or dataset card, never from a search result.",
        "",
        f"Investigation date: **{nvidia.get('inspected_utc') or 'unavailable'}**.",
        "",
        "## Every source, at a glance",
        "",
    ]
    lines += md_table(
        ["Source", "Kind", "Licence", "Assets", "Automotive relevance", "Decision"],
        [[f"[{s.get('name')}]({s.get('url')})", s.get("kind"), s.get("licence"),
          s.get("asset_count") if s.get("asset_count") is not None else "not counted",
          s.get("automotive_relevance"), s.get("status")] for s in sources],
    )
    statuses = [
        ("approved_for_acquisition", "Inspected and approved for acquisition"),
        ("inspected_not_acquired", "Inspected, holds nothing worth acquiring"),
        ("rejected_licence", "Rejected on licence"),
        ("not_found_in_checked_sources", "Searched, nothing found"),
    ]
    lines += ["", "## Decision summary", ""]
    lines += md_table(["Decision", "Sources"],
                      [[title, sum(1 for s in sources if s.get("status") == key)] for key, title in statuses])

    lines += ["", "## Approved for acquisition", ""]
    for source in sources:
        if source.get("status") != "approved_for_acquisition":
            continue
        lines += [
            f"### {source.get('name')}",
            "",
            f"- URL: {source.get('url')}",
            f"- Publisher: {source.get('publisher')}",
            f"- Licence: **{source.get('licence')}**" + (f" ({source.get('licence_url')})" if source.get("licence_url") else ""),
            f"- Commercial use: {source.get('commercial_use_permitted')} - redistribution: {source.get('redistribution_permitted')} - attribution required: {source.get('attribution_required')}",
            f"- Restrictions: {source.get('download_restrictions')}",
            f"- Formats: {', '.join(source.get('formats') or [])}",
            f"- Assets: {source.get('asset_count') if source.get('asset_count') is not None else 'not counted'}"
            + (f" - {source.get('asset_count_basis')}" if source.get("asset_count_basis") else ""),
            f"- What was inspected: {source.get('inspected')}",
            f"- Licence evidence: {source.get('licence_evidence')}",
            "",
        ]

    lines += [
        "## Automotive prefixes in the SimReady set",
        "",
        "The SimReady catalogue is mixed: food, kitchenware, packaging, medical and warehouse assets sit",
        "beside the automotive ones. The directory prefix is the only reliable way to tell them apart, so",
        "this table is the mapping the acquisition plan uses. A prefix that holds no automotive geometry",
        "is never mapped.",
        "",
    ]
    rows = []
    for prefix, count in sorted(facts["simready_prefix_file_counts"].items()):
        key = prefix.rstrip("_").lower()
        rows.append([f"`{prefix}`", count or 0, facts["simready_stored_by_group"].get(key, 0),
                     mapped_label(key, facts)])
    lines += md_table(["Prefix", "Files in the mirror", "Stored assets", "Phase 5 plan"], rows)
    lines += [
        "",
        "`transmissionSystem_` holds **0 files in the GLB mirror**: the plan's mapping of it acquires",
        "nothing. It stays mapped so a future file under that prefix is picked up rather than silently",
        "dropped.",
        "",
        "### Service-part prefixes",
        "",
    ]
    service = next((s for s in sources if s.get("id") == "nvidia-simready-assets"), {}).get("service_part_prefixes") or {}
    lines += md_table(["Prefix", "Files", "What it holds", "Acquired"], [
        ["`factory_`", service.get("factory_", "n/a"), "Workshop bolts, M4 to M20, loose and tight", "yes - Fasteners_And_Small_Parts"],
        ["`hardware_`", service.get("hardware_", "n/a"), "Brackets", "yes - Fasteners_And_Small_Parts"],
        ["`screw_`", service.get("screw_", "n/a"), "One screw", "yes - Fasteners_And_Small_Parts"],
        ["`consumable_`", service.get("consumable_", "n/a"), "Filters, belts, fuses, bulbs, seals and hoses among workshop supplies", "only the named automotive files"],
    ])
    lines += [
        "",
        "`consumable_` is the one prefix where a prefix match would have been wrong. Its 77 files include",
        "coolant bottles, cleaning cloths, sealants and additives: workshop consumables, not automotive",
        "components. The plan therefore names the automotive service files individually instead of mapping",
        "the prefix, and every other file stays unacquired and is reported as `skipped_unmapped`.",
        "",
        "## Searched and not acquired, with the reason",
        "",
    ]
    for source in sources:
        if source.get("status") == "approved_for_acquisition":
            continue
        lines += [
            f"### {source.get('name')} - `{source.get('status')}`",
            "",
            f"- URL: {source.get('url')}",
            f"- Licence: {source.get('licence')}" + (f" ({source.get('licence_url')})" if source.get("licence_url") else ""),
            f"- What was inspected: {source.get('inspected')}",
            f"- Automotive relevance: {source.get('automotive_relevance')}",
            f"- **Decision: {source.get('rejection_reason')}**",
            "",
        ]
    lines += [
        "## What this means",
        "",
        "NVIDIA publishes one large automotive 3D collection that can be redistributed: the SimReady set,",
        "under CC BY 4.0. Everything else NVIDIA publishes that touches vehicles is sensor data, a",
        "reconstructed driving scene, a gated contributor dataset or a non-commercial catalogue. The",
        "repository therefore gains automotive assets from NVIDIA, but only from SimReady, and every one of",
        "them is a measured generic part or assembly with no OEM identity.",
        "",
    ]
    write_text(REPORTS / "NVIDIA_SOURCE_DISCOVERY.md", "\n".join(lines))


def write_inventory_report(nvidia: dict, facts: dict) -> None:
    sources = nvidia.get("sources") or []
    lines = [
        "# NVIDIA dataset inventory",
        "",
        "What each inspected dataset actually contains, as opposed to what its title suggests. A count is",
        "recorded only where the dataset's own card, manifest or file listing states it.",
        "",
    ]
    lines += md_table(
        ["Dataset", "Publisher", "Assets", "Size", "Formats", "Licence", "Automotive candidates"],
        [[s.get("name"), s.get("publisher"),
          s.get("asset_count") if s.get("asset_count") is not None else "not counted",
          f"{s.get('total_bytes'):,} bytes" if isinstance(s.get("total_bytes"), int) else "not stated",
          ", ".join(s.get("formats") or []) or "-", s.get("licence"),
          facts["automotive_files"] if s.get("id") == "nvidia-simready-assets" else "none"]
         for s in sources],
    )

    simready = next((s for s in sources if s.get("id") == "nvidia-simready-assets"), {})
    lines += [
        "",
        "## NVIDIA SimReady Assets",
        "",
        f"- {simready.get('asset_count', 'unavailable')} assets, {simready.get('total_bytes', 0):,} bytes in the GLB mirror.",
        "- Each package is a SimReady digital twin: a USD stage with PhysX, MuJoCo and Newton payloads, a",
        "  physics description, textures and 256 px and 512 px thumbnails.",
        f"- Automotive geometry across {len(facts['simready_prefix_file_counts'])} prefixes: **{facts['automotive_files']} files**.",
        f"  Of those, {facts['mapped_automotive_files']} fall under a prefix the Phase 5 plan maps, and",
        f"  {facts['id_mapped_files']} more are named one by one in its `id_map` (all inside the",
        "  `consumable_` prefix, whose other 46 files are workshop supplies). The remainder was acquired",
        "  in an earlier phase or sits above the remaining per-source budget.",
        "- The catalogue is mixed, so the prefix - not the dataset title - is what separates an automotive",
        "  part from a kitchen appliance.",
        "",
        "## NVIDIA USDCraft-Daily-10K",
        "",
    ]
    usdcraft = next((s for s in sources if s.get("id") == "nvidia-usdcraft-daily-10k"), {})
    adjacent = usdcraft.get("automotive_adjacent_categories") or []
    lines += [
        f"- {usdcraft.get('asset_count', 'unavailable')} objects in 2,500 categories across 12 families, "
        "Apache 2.0, one `physx/model.usdc` per object.",
        "- Each object was authored from a text prompt by a language model and compiled into a PhysX stage",
        "  with cloth, thin shells, soft volumes, rods, rigid parts, joints, collision geometry and masses.",
        "- The 12 families are apparel, home textiles, bags and soft containers, soft filled goods, soft",
        "  food, rubber and inflatables, paper and film, cables and ropes, home and office hybrids,",
        "  outdoor/sports/industrial/medical, legacy completion and liquid containers.",
        "- **No family holds a vehicle, engine, drivetrain, brake, suspension part or body panel.** The",
        "  dataset's own category tables for all 12 families were read in full to establish this.",
        "",
        f"It has {len(adjacent)} automotive-adjacent categories. They are listed here because they are the",
        "tempting ones, and every one is an accessory or soft good around a vehicle rather than a component",
        "of it:",
        "",
    ]
    lines += [f"- {name}" for name in adjacent]
    lines += [
        "",
        "Acquiring them would raise the component count without adding an automotive component, so none",
        "was acquired. The dataset's shape is also against it: a deformable PhysX stage converted to GLB",
        "loses the cloth, soft-body and physics data the asset exists to provide.",
        "",
        "## SimReady Central",
        "",
        f"- {facts['simready_central_submissions']} submissions in the reviewed list. Every one is robotics,",
        "  industrial or household: robot arms, grippers, AGVs, industrial scanners, electrical equipment",
        "  and soft household goods. None is an automotive OEM.",
        "- The asset-bearing dataset is gated for contributors (manual approval, organization account). The",
        "  public GitHub mirror holds only the lists of reviewed package URLs, not the assets.",
        "",
        "## Sources with nothing to acquire",
        "",
    ]
    for source in sources:
        if source.get("status") == "approved_for_acquisition":
            continue
        lines.append(f"- **{source.get('name')}**: {source.get('rejection_reason')}")
    lines.append("")
    write_text(REPORTS / "NVIDIA_DATASET_INVENTORY.md", "\n".join(lines))


def write_licence_report(nvidia: dict, facts: dict, assets: list[dict]) -> None:
    sources = nvidia.get("sources") or []
    lines = [
        "# NVIDIA licence audit",
        "",
        "The Phase 5 brief requires that NVIDIA content is not treated as carrying one universal licence.",
        "This audit records, per source, the exact licence that applies, where its text was read, and what",
        "it permits.",
        "",
        "## The licence of each source",
        "",
    ]
    lines += md_table(
        ["Source", "Licence", "Commercial", "Redistribution", "Attribution", "Evidence read"],
        [[s.get("name"), s.get("licence"), s.get("commercial_use_permitted"),
          s.get("redistribution_permitted"), s.get("attribution_required"), s.get("licence_evidence")]
         for s in sources],
    )
    lines += [
        "",
        "## The permissions this audit keeps apart",
        "",
    ]
    lines += md_table(["Permission", "What it means here", "Sources"], [
        ["Open source", "A code licence that also covers distributed data", "USDCraft-Daily-10K (Apache 2.0), Omniverse Camera Lab (BSD-3-Clause)"],
        ["Open data", "A dataset published for reuse under a data licence", "SimReady Assets (CC BY 4.0), NuRec-AV-Object-Benchmark (CC BY 4.0), FORM-HOI (CC BY 4.0)"],
        ["Free download", "The file can be fetched at no cost. This grants no other right", "every source listed here; only some permit redistribution"],
        ["Free for commercial use", "Commercial use is allowed", "SimReady, USDCraft, Camera Lab, the NuRec benchmark, FORM-HOI"],
        ["Redistribution permitted", "The files may be stored and served by this repository", "SimReady Assets and its GLB mirror, USDCraft, Camera Lab, the NuRec benchmark"],
        ["Redistribution restricted", "The files may not be redistributed", "AllSides Catalogue, PhysicalAI-Autonomous-Vehicles, NuRec, SimReady Central assets"],
        ["Attribution required", "Creator and licence must be credited", "every CC BY and Apache/BSD source"],
        ["Non-commercial only", "Commercial use is forbidden", "AllSides Catalogue (labelled non_commercial by its source API)"],
        ["Unknown licence", "No grant can be relied on", "none: every source here states a licence"],
    ])
    lines += ["", "## Per-source decision", ""]
    for source in sources:
        lines += [
            f"### {source.get('name')}",
            "",
            f"**Licence: {source.get('licence')}** - **decision: `{source.get('status')}`**",
            "",
            f"> {source.get('licence_evidence')}",
            "",
        ]
        if source.get("status") == "approved_for_acquisition":
            lines += [
                "Stored assets from this source carry NVIDIA, the licence and the source URL in their own",
                "`metadata.json` `attribution_text`, and in `LICENSE-ATTRIBUTION.txt`.",
                "",
            ]
        elif source.get("rejection_reason"):
            lines += [f"Not acquired: {source.get('rejection_reason')}", ""]

    lines += [
        "## Attribution as stored",
        "",
        f"{facts['attribution_assets']} stored assets require attribution; {facts['cc0_assets']} are CC0 1.0,",
        "which requires none. `LICENSE-ATTRIBUTION.txt` is generated from the asset metadata at build time,",
        "so a CC BY asset cannot exist in the index without an attribution line naming its creator, its",
        "licence and its source URL.",
        "",
        "## What was never done",
        "",
        "- No source behind a login, a payment or an access request was downloaded from.",
        "- No NVIDIA asset was treated as public domain. Every SimReady asset is CC BY 4.0 and is credited.",
        "- No non-commercial source was acquired.",
        "- No licence, attribution, asset id or asset already in the repository was weakened or edited.",
        "",
    ]
    write_text(REPORTS / "NVIDIA_LICENCE_AUDIT.md", "\n".join(lines))


def write_nvidia_asset_report(nvidia: dict, facts: dict, assets: list[dict]) -> None:
    lines = [
        "# NVIDIA automotive assets",
        "",
        "Which automotive geometry the NVIDIA sources hold, prefix by prefix, and which of it this",
        "repository stores. A prefix with files that the plan does not map is shown with 0 acquired and the",
        "reason, rather than being left out.",
        "",
        "## Prefix by prefix",
        "",
    ]
    rows = []
    for prefix, count in sorted(facts["simready_prefix_file_counts"].items()):
        key = prefix.rstrip("_").lower()
        rows.append([f"`{prefix}`", count or 0, facts["simready_stored_by_group"].get(key, 0),
                     mapped_label(key, facts)])
    lines += md_table(["Prefix", "Files in the mirror", "Stored assets", "Phase 5 plan"], rows)
    lines += [
        "",
        "`Stored assets` counts the assets in `ASSET_INDEX.json` whose SimReady source file starts with that",
        "prefix. It includes assets acquired in earlier phases, which is why a prefix can show more stored",
        "assets than the most recent run downloaded.",
        "",
        "## Assets acquired in this phase",
        "",
    ]
    if facts["new_asset_ids"]:
        by_group: dict[str, list[str]] = {}
        for asset_id in facts["new_asset_ids"]:
            asset = next((a for a in assets if a.get("asset_id") == asset_id), None)
            group = (simready_group(asset) if asset else None) or "other"
            by_group.setdefault(group, []).append(asset_id)
        for group in sorted(by_group):
            lines += [f"### `{group}` ({len(by_group[group])})", ""]
            lines += [f"- `{asset_id}`" for asset_id in sorted(by_group[group])]
            lines.append("")
    else:
        lines += [
            "No asset was acquired in this phase: no acquisition run recorded a validated asset from the",
            "Phase 5 plan, so there is nothing to list. The plan, the ingestion path and the validation",
            "are in place; the run itself found no new file to take.",
            "",
        ]

    lines += [
        "## What these assets are, and what they are not",
        "",
        "Every acquired NVIDIA asset is a **SimReady measured model at real-world scale**: geometry authored",
        "for physics simulation, with semantic grouping and a real size in metres. That makes it a class B",
        "asset and a good visual and physics stand-in.",
        "",
        "None is OEM CAD. No acquired NVIDIA asset states an OEM part number, a tolerance, a service drawing,",
        "a fitment or a vehicle application. Therefore:",
        "",
        "- every acquired asset stays compatibility state **C** (generic / unknown);",
        "- none is accuracy class **A** (verified engineering CAD with documented dimensions);",
        "- the repository does not claim a SimReady M8 bolt is the bolt for any particular vehicle, and does",
        "  not claim two variants of a control arm are interchangeable because they look alike.",
        "",
        "## Industrial assets deliberately not taken",
        "",
        "The SimReady directory also holds `vehicleSupport_` (axle stands, differential stands), `serviceTool_`",
        "(AC recharge machines, brake-piston wind-back kits), `testingTool_`, `handTool_` and `equipment_`.",
        "These support work on a vehicle; they are not parts of one. They are excluded from the plan and",
        "recorded here so the exclusion is visible rather than silent.",
        "",
        "## Categories this filled",
        "",
        "Categories the Phase 5 brief named as missing, and what the NVIDIA set supplied:",
        "",
    ]
    stored = facts["simready_stored_by_group"]
    fasteners = stored.get("factory", 0) + stored.get("hardware", 0) + stored.get("screw", 0)
    hvac = stored.get("consumable", 0) + stored.get("hvac", 0)
    steering = stored.get("steering", 0)
    decided = [
        ("Fasteners_And_Small_Parts", "factory_ bolts (M4 to M20), hardware_ brackets, screw_",
         f"{fasteners} assets stored" if fasteners else "none stored"),
        ("HVAC_System", "consumable_ cabin filters, plus hvac_ vent-system parts",
         f"{hvac} assets stored" if hvac else "none stored"),
        ("Steering_Components", "steering_ rack boot and inner/outer tie rods",
         f"{steering} assets stored" if steering else "none stored"),
        ("AC compressor, condenser, evaporator, blower motor, expansion valve", "none in the SimReady set: the hvac_ prefix is vent-system ducts only", "still missing"),
        ("Transmission_Components (CVT, torque converter)", "no CVT or torque converter in any approved source", "still missing"),
        ("Electrical_Components (wiring harness, EV inverter)", "no wiring harness or EV inverter in any approved source", "still missing"),
        ("OEM-specific components", "no OEM part or OEM part number in any approved source", "still missing"),
    ]
    lines += md_table(["Area", "What NVIDIA supplied", "Result"],
                      [[a, b, c] for a, b, c in decided])
    lines.append("")
    write_text(REPORTS / "NVIDIA_AUTOMOTIVE_ASSET_REPORT.md", "\n".join(lines))


def write_usd_report(nvidia: dict, assets: list[dict]) -> None:
    conv = nvidia.get("conversion") or {}
    formats: dict[str, int] = {}
    for asset in assets:
        key = str(asset.get("original_file_format") or "GLB").upper()
        formats[key] = formats.get(key, 0) + 1
    converted = sum(n for k, n in formats.items() if k != "GLB")
    lines = [
        "# NVIDIA USD conversion report",
        "",
        "What conversion between NVIDIA's formats and the viewer's GLB format involves, what was actually",
        "executed, and what a conversion loses.",
        "",
        "## Format support",
        "",
    ]
    lines += md_table(["Format", "Role", "Handled by", "Status"], [
        ["USD / USDA / USDC", "NVIDIA's authoring format for SimReady and USDCraft", "OpenUSD (pxr) or a USD-capable glTF exporter", "documented, not executed"],
        ["USDZ", "Packaged USD; NuRec ships reconstructed scenes in it", "OpenUSD, then a glTF exporter", "documented, not executed"],
        ["OBJ", "Mesh exchange", "`CAD_Conversion/convert_to_glb.py` (trimesh)", "installed, exercised by CI"],
        ["FBX", "DCC exchange format", "not supported: no stdlib parser and no FBX SDK", "not supported"],
        ["STL", "3D-print and scanned mesh", "`CAD_Conversion/convert_to_glb.py` (trimesh)", "installed, exercised by CI"],
        ["glTF / GLB", "The viewer and storage format", "ingested directly by the acquisition pipeline", "native"],
    ])
    lines += [
        "",
        "## What was executed in this phase",
        "",
        f"- Conversions executed: **{converted}**. Stored assets by original format: "
        + ", ".join(f"{k}: {v}" for k, v in sorted(formats.items())) + f" (of {len(assets)}).",
        "- Every NVIDIA asset acquired is already GLB, served by the CodePawl mirror. No USD file was",
        "  downloaded, so no conversion was needed for any stored asset and none is claimed here.",
        "- The USD-only sources were ruled out before conversion became relevant: AllSides and the gated",
        "  PhysicalAI datasets on licence, USDCraft-Daily-10K on holding no automotive geometry.",
        "",
        f"**{conv.get('tested_note') or 'No USD conversion was executed in this phase.'}**",
        "",
        "The toolchain named above (`" + str(conv.get("usd_tooling") or "OpenUSD") + "`) is not installed in this",
        "repository's CI, and the project is maintained from a device with no shell. A USD to GLB conversion",
        "is therefore recorded as a documented path with its losses, not as a capability the repository has",
        "demonstrated.",
        "",
        "## What a conversion would lose",
        "",
    ]
    lines += [f"- {note}" for note in (conv.get("lossy_paths_documented") or [])]
    lines += [
        "",
        "## The rules the pipeline already enforces for every conversion",
        "",
        "These are what the pipeline does for the mesh formats it supports, and what a USD path would have",
        "to do as well:",
        "",
        "1. Keep the original source file; never overwrite it with the converted output.",
        "2. Record the original file's SHA-256 and the converted file's SHA-256 separately.",
        "3. Record the conversion software, its version and the conversion settings.",
        "4. Validate the output GLB geometry, its textures and its dimensions before it is stored.",
        "5. Load the result in the viewer before calling it validated.",
        "6. Never count an unconverted source file as a validated GLB.",
        "",
        "Steps 2 and 3 have not yet been exercised, because no non-GLB source has been acquired. The fields",
        "exist in the metadata schema and stay empty until one is.",
        "",
        "## Preservation checklist for a future conversion",
        "",
    ]
    lines += md_table(["What must survive", "How the pipeline records it"], [
        ["Geometry", "the GLB is re-parsed after conversion; triangle, vertex and mesh counts go into `glb_report`"],
        ["Materials", "material count per asset; a material lost in conversion shows as a lower count"],
        ["Textures", "texture and image counts plus the embedded flag in `texture_info`"],
        ["Hierarchy", "node count and node names; the exploded-view builder reads the real node tree"],
        ["Transformations", "node TRS read from the file and never recomputed by `exploded_view_builder.py`"],
        ["Component names", "mesh and node names kept exactly as they appear in the file; never renamed"],
        ["Object identifiers", "the asset id derives from the source file name and is stable"],
        ["Articulation metadata", "not representable in GLB: recorded as lost in the notes of the asset that has it"],
    ])
    lines.append("")
    write_text(REPORTS / "NVIDIA_USD_CONVERSION_REPORT.md", "\n".join(lines))


def write_master_report(nvidia: dict, facts: dict, assets: list[dict], vehicles: list[dict],
                        iran_vehicles: list[dict], oem: dict, assemblies: dict, latest: dict) -> None:
    summary = (load_json(ASSET_INDEX) or {}).get("summary") or {}
    latest_totals = latest.get("totals") or {}
    by_type = summary.get("by_asset_type") or {}
    by_category = summary.get("by_component_category") or {}
    by_licence = summary.get("by_license_type") or {}
    by_accuracy = summary.get("by_accuracy_class") or {}
    compat = (load_json(DATA / "compatibility" / "index.json") or {}).get("counts") or {}
    sources = nvidia.get("sources") or []

    lines = [
        "# Phase 5 master report",
        "",
        "Generated by `07_TOOLS_AND_CONVERSION/Intelligence/build_phase5.py` from the committed asset index,",
        "the derived intelligence data under `data/`, the acquisition report and the NVIDIA source audit.",
        "Every count is computed at build time; none is typed in by hand. A value with no source file is",
        "written as `unavailable` rather than estimated.",
        "",
        "## The library as it stands",
        "",
    ]
    lines += md_table(["Measure", "Value"], [
        ["Stored 3D assets", summary.get("total_assets", len(assets))],
        ["Complete vehicles", by_type.get("complete_vehicle", 0)],
        ["Individual components", by_type.get("component", 0)],
        ["Downloaded into the tree", (summary.get("by_download_status") or {}).get("downloaded", 0)],
        ["Stored as GitHub Release assets", (summary.get("by_download_status") or {}).get("external_storage", 0)],
        ["Total size of stored files", f"{summary.get('downloaded_assets_bytes', 0):,} bytes"],
        ["Total triangles", f"{summary.get('downloaded_assets_triangles', 0):,}"],
        ["Commercial use permitted", summary.get("commercial_use_permitted_true", 0)],
        ["Licence mix", ", ".join(f"{k}: {v}" for k, v in sorted(by_licence.items()))],
        ["Accuracy classes", ", ".join(f"{k}: {v}" for k, v in sorted(by_accuracy.items()))],
        ["Categories populated", sum(1 for v in by_category.values() if v)],
        ["Vehicle records", len(vehicles)],
        ["Iranian-market vehicle records", len(iran_vehicles)],
        ["Compatibility states A / B / C", f"{compat.get('A', 0)} / {compat.get('B', 0)} / {compat.get('C', 0)}"],
    ])

    lines += [
        "",
        "## The pipeline stage by stage",
        "",
        "Each row is a separate stage. A discovered candidate is not a download, a download is not a",
        "validated asset, and no stage is counted twice.",
        "",
    ]
    lines += md_table(["Stage", "Count", "Source of the number"], [
        ["Assets in the library now", summary.get("total_assets", len(assets)), "`ASSET_INDEX.json`"],
        ["Assets before the Phase 5 acquisitions", facts["baseline_total"], "now minus the Phase 5 assets below"],
        ["Assets acquired by the Phase 5 plan", len(facts["new_asset_ids"]), "`validated_asset_ids` in `acquisition_report.json`, plus assets whose metadata names a source with `phase_added: phase5`"],
        ["NVIDIA automotive file names discovered", facts["automotive_files"], "the SimReady `glb/` tree listing, automotive prefixes"],
        ["Of those, under a prefix the plan maps", facts["mapped_automotive_files"], "`acquisition_plan.json` `prefix_map`"],
        ["Individually named files the plan maps", facts["id_mapped_files"], "`acquisition_plan.json` `id_map`"],
        ["Downloaded in the latest run", int(latest_totals.get("assets_downloaded") or 0), f"run `{latest.get('run_id')}`"],
        ["Converted in the latest run", int(latest_totals.get("assets_converted") or 0), f"run `{latest.get('run_id')}`"],
        ["Validated GLB in the latest run", int(latest_totals.get("assets_validated") or 0), f"run `{latest.get('run_id')}`"],
        ["Rejected in the latest run", int(latest_totals.get("assets_rejected") or 0), f"run `{latest.get('run_id')}`"],
        ["Duplicates skipped by SHA-256", int(latest_totals.get("assets_duplicate_skipped") or 0), f"run `{latest.get('run_id')}`"],
        ["Download failures", int(latest_totals.get("assets_failed_download") or 0), f"run `{latest.get('run_id')}`"],
    ])
    lines += [
        "",
        "The `assets_already_present` and `assets_skipped_unmapped_part` totals are summed over every",
        "source, and several sources read the same dataset, so those two numbers would count a file more",
        "than once. They are therefore kept per source in",
        "[`ASSET_ACQUISITION_REPORT.md`](ASSET_ACQUISITION_REPORT.md) and left out of this table.",
        "",
    ]

    lines += ["", "## Category counts", ""]
    lines += md_table(["Category", "Assets", "Added by NVIDIA"],
                      [[cat, n, facts["category_delta"].get(cat, 0)]
                       for cat, n in sorted(by_category.items(), key=lambda kv: (-kv[1], kv[0]))])

    lines += [
        "",
        "## NVIDIA: the finding that mattered",
        "",
        "NVIDIA's SimReady set already held a large amount of automotive geometry that this repository's",
        "acquisition plan had never mapped. The plan covered 15 prefixes and counted everything else in the",
        "shared directory as `skipped_unmapped`. Among the unmapped files were whole engine assemblies",
        "(`engineAssembly_`: V6, V8, V12 and electric), wheel and tyre assemblies (`wheelAssembly_`), the",
        "assembled car frame (`carFrame_`), engine gaskets (`engine_gasket_`), steering-rack parts",
        "(`steering_`), workshop bolts and brackets (`factory_`, `hardware_`, `screw_`), and the automotive",
        "service parts inside `consumable_` (engine and cabin filters, timing and serpentine belts, blade",
        "fuses and relays, automotive bulbs, oil seals, coolant and fuel hoses). The Phase 5 plan maps them.",
        "",
        "The cap that had been hiding some of these was the per-file size limit: the measured V6 and V12",
        "engine assemblies are about 19 MB and the car frame about 18 MB, so a 12 MB cap dropped them.",
        "A source's own `max_file_bytes` now governs both candidate selection and the download cap, and",
        "the plan default is raised to 20 MiB, still well under GitHub's 50 MiB soft limit.",
        "",
        "The other half of the finding is a limit. The NVIDIA sources most likely to hold OEM automotive",
        "geometry hold none under a redistribution-permitting licence:",
        "",
    ]
    lines += md_table(["Source", "What it would give", "Why it could not be used"], [
        ["USDCraft-Daily-10K", "10,000 Apache 2.0 objects", "deformable everyday objects: no vehicle, engine, drivetrain or body geometry; its 24 automotive-adjacent categories are car covers, mats, sunshades and soft goods"],
        ["SimReady Central", "OEM-contributed SimReady packages", "the reviewed list is robotics and industrial only, and the asset dataset is gated for contributors"],
        ["AllSides Catalogue", "OpenUSD SimReady packages", "non-commercial licence with no redistribution grant"],
        ["PhysicalAI-Autonomous-Vehicles", "driving sensor data", "gated, licence `other`, and it is sensor data rather than geometry"],
        ["NuRec", "reconstructed driving scenes", "gated, licence `other`, and scenes rather than components"],
        ["NVIDIA GitHub / Isaac Sim samples", "simulator sample assets", "distributed under the simulator's own licence, not as a redistributable asset dataset"],
    ])
    lines += [
        "",
        f"Of the {len(sources)} NVIDIA sources audited: {sum(1 for s in sources if s.get('status') == 'approved_for_acquisition')} "
        "approved for acquisition, the rest inspected and rejected for the reasons in",
        "[`NVIDIA_SOURCE_DISCOVERY.md`](NVIDIA_SOURCE_DISCOVERY.md) and",
        "[`NVIDIA_LICENCE_AUDIT.md`](NVIDIA_LICENCE_AUDIT.md).",
        "",
        "## Honesty notes",
        "",
        "- **No OEM part number and no fitment is recorded for any asset.** Every stored asset is",
        "  compatibility state C. The OEM drop is empty because no parts catalogue was searched or licensed;",
        "  the state A and B engine exists and rejects any entry without evidence.",
        "- **No USD to GLB conversion was executed.** Every acquired NVIDIA asset is already GLB, so no",
        "  stored file depends on an untested conversion path.",
        "- **Exploded positions are a computed radial layout** with `mechanical_relationship_claimed: false`.",
        "  They show how a model comes apart visually; they do not assert a mechanical assembly order.",
        "- **Accuracy classes are unchanged where the evidence is unchanged.** A SimReady part is class B",
        "  (measured geometry, no OEM identification) and never class A (verified engineering CAD).",
        "- **No industrial asset was added to raise a count.** Garage stands, service tools and workshop",
        "  equipment stay out of the automotive categories.",
        "",
        "## The Phase 5 report set",
        "",
    ]
    for name, title in [
        ("NVIDIA_SOURCE_DISCOVERY.md", "every NVIDIA 3D source, its licence and the decision"),
        ("NVIDIA_DATASET_INVENTORY.md", "what each inspected dataset actually contains"),
        ("NVIDIA_LICENCE_AUDIT.md", "the licence of each source, quoting its own file"),
        ("NVIDIA_AUTOMOTIVE_ASSET_REPORT.md", "the automotive geometry found per prefix and what was stored"),
        ("NVIDIA_USD_CONVERSION_REPORT.md", "the conversion path, what was tested and what it loses"),
        ("OEM_CROSS_REFERENCE_REPORT.md", "the compatibility states, the evidence rule, its rejections"),
        ("IRANIAN_VEHICLE_DATABASE_REPORT.md", "the 21 Iranian-market vehicles and what is known about each"),
        ("ASSET_ACQUISITION_REPORT.md", "every acquisition run, stage by stage"),
        ("VIEWER_COMPARISON_REPORT.md", "the viewer and its comparison mode"),
        ("COMPARISON_ENGINE_REPORT.md", "compare mode and the limits it states"),
        ("ASSEMBLY_COVERAGE_REPORT.md", "exploded assemblies and the evidence they do and do not carry"),
        ("MISSING_ASSETS_REPORT.md", "what is still missing, per component group"),
        ("PHASE5_REPORT.md", "the Phase 5 development summary"),
        ("UI_IMPROVEMENTS_REPORT.md", "the viewer feature set"),
    ]:
        lines.append(f"- [`{name}`]({name}) - {title}")
    lines += [
        "",
        "Attribution for every stored CC BY asset: [`LICENSE-ATTRIBUTION.txt`](../../LICENSE-ATTRIBUTION.txt).",
        "",
    ]
    write_text(REPORTS / "PHASE5_MASTER_REPORT.md", "\n".join(lines))


def write_acquisition_report(facts: dict, runs: list[dict], latest: dict, latest_totals: dict,
                             assets: list[dict]) -> None:
    lines = [
        "# Asset acquisition report",
        "",
        "Every recorded acquisition run, in order, with the stage counts the pipeline itself wrote to",
        "`06_METADATA/Acquisition/acquisition_report.json`. Nothing here is estimated.",
        "",
        f"- Runs recorded: **{len(runs)}**",
        f"- Latest run: **{latest.get('run_id') or 'none'}**",
        "",
    ]
    if runs:
        lines += md_table(
            ["Run", "Discovered", "Downloaded", "Converted", "Validated", "Rejected", "Duplicates", "Already present", "Unmapped", "Bytes stored"],
            [[r.get("run_id"), (r.get("totals") or {}).get("assets_discovered"),
              (r.get("totals") or {}).get("assets_downloaded"), (r.get("totals") or {}).get("assets_converted"),
              (r.get("totals") or {}).get("assets_validated"), (r.get("totals") or {}).get("assets_rejected"),
              (r.get("totals") or {}).get("assets_duplicate_skipped"), (r.get("totals") or {}).get("assets_already_present"),
              (r.get("totals") or {}).get("assets_skipped_unmapped_part"), (r.get("totals") or {}).get("bytes_stored")]
             for r in runs[-12:]],
        )
        if len(runs) > 12:
            lines += ["", f"… the {len(runs) - 12} earlier runs are in the data file."]
    else:
        lines += ["No acquisition run is recorded."]

    lines += ["", "## The latest run, per source", ""]
    latest_sources = latest.get("sources") or []
    if latest_sources:
        keys = sorted({k for s in latest_sources for k, v in s.items() if isinstance(v, int)})
        lines += md_table(["Source"] + keys, [[s.get("id")] + [s.get(k, 0) for k in keys] for s in latest_sources])
    else:
        lines += ["The latest run recorded no per-source detail."]

    lines += ["", "## Storage", ""]
    summary = (load_json(ASSET_INDEX) or {}).get("summary") or {}
    by_status = summary.get("by_download_status") or {}
    lines += md_table(["Storage tier", "Assets", "Why"], [
        ["Git tree", by_status.get("downloaded", 0), "metadata, previews and every GLB under GitHub's 50 MiB soft limit"],
        ["GitHub Release assets", by_status.get("external_storage", 0), "bulk binaries kept out of the tree; `asset_url` in metadata and in `ASSET_INDEX.json`"],
    ])
    lines += [
        "",
        "The release strategy is unchanged: Git holds the metadata, the schemas and the index; a large",
        "binary is uploaded to a release and referenced by `asset_url` and SHA-256, so the viewer resolves",
        "it without the file ever entering the tree.",
        "",
        "## Failures and rejections",
        "",
    ]
    failures = latest.get("failures") or []
    rejections = latest.get("rejections") or []
    if failures:
        lines += md_table(["Source", "URL", "Reason"],
                          [[f.get("source_id"), f.get("url"), f.get("reason")] for f in failures[:40]])
    elif rejections:
        lines += md_table(["Source", "Asset", "Reason"],
                          [[r.get("source_id"), r.get("asset_id"), r.get("reason")] for r in rejections[:40]])
    else:
        lines += ["The latest run recorded no download failure and no rejection."]
    lines.append("")
    write_text(REPORTS / "ASSET_ACQUISITION_REPORT.md", "\n".join(lines))


def write_assembly_report(assemblies: dict, exploded_assets: list[dict]) -> None:
    systems = assemblies.get("systems") or []
    lines = [
        "# Assembly coverage report",
        "",
        "Source: `data/exploded/assemblies.json` and `data/exploded/index.json`.",
        "",
        f"- Systems tracked: **{len(systems)}**",
        f"- Mechanically verified assemblies: **{assemblies['counts']['mechanically_verified_assemblies']}**",
        f"- Visual exploded assemblies: **{assemblies['counts']['visual_assemblies']}**",
        "",
    ]
    lines += md_table(
        ["System", "Component categories", "Assets", "Verified assemblies", "Visual assemblies", "State"],
        [[s.get("title"), ", ".join(s.get("component_categories") or []),
          sum((s.get("generic_component_assets") or {}).values()),
          len(s.get("mechanically_verified_assemblies") or []),
          len(s.get("visual_assemblies") or []), s.get("state")] for s in systems],
    )
    lines += [
        "",
        "## The rule for an assembly claim",
        "",
        "A system assembly is promoted to mechanically verified only when a source documents its",
        "component parent/child relationships, with an evidence URL and date. No source in this repository",
        "does, so every system stays `no_evidence_backed_mechanical_assembly` and the exploded view stays a",
        "labelled visualisation.",
        "",
        "## The exploded assemblies that exist",
        "",
    ]
    if exploded_assets:
        lines += md_table(["Asset", "Assembly", "Nodes", "Offset factor", "Basis", "Mechanical claim"],
                          [[a.get("asset_id"), a.get("assembly_id"), a.get("node_count"),
                            a.get("offset_factor"), a.get("positions_basis"),
                            a.get("mechanical_relationship_claimed")] for a in exploded_assets])
    else:
        lines += ["No exploded assembly is recorded."]
    lines += [
        "",
        "Each exploded record is built by `07_TOOLS_AND_CONVERSION/GLB_Optimization/exploded_view_builder.py`",
        "from the GLB's own node hierarchy: node names, local transforms and parent chains are read from the",
        "file, and the offset is a computed radial direction from the assembly centre. The record states",
        "`mechanical_relationship_claimed: false`, and the viewer repeats that beside the slider, so a user",
        "never reads the animation as a disassembly order.",
        "",
        "## What would let a system claim a real assembly",
        "",
        "A SimReady package does carry a physics description and, for articulated assets, joint definitions.",
        "Turning those into an evidence-backed mechanical assembly is possible, and it is not done here: it",
        "would need the joint graph read out of the USD payload and recorded per component with its source.",
        "Until then the honest state is the one above, and the repository does not claim that a set of parts",
        "that look like an engine actually assemble into one.",
        "",
    ]
    write_text(REPORTS / "ASSEMBLY_COVERAGE_REPORT.md", "\n".join(lines))


def write_missing_assets_report(facts: dict, scan: dict, component_files: dict) -> None:
    targets = scan.get("targets") or []
    empty_categories = [name for name, doc in sorted(component_files.items()) if not doc.get("asset_count")]
    lines = [
        "# Missing assets report",
        "",
        "What is still missing after Phase 5, per component group, with the state of the search for each.",
        "A group is only called not found for a source that was actually inspected.",
        "",
        "## The Phase 5 priority gaps",
        "",
    ]
    priority = [
        ("Fasteners and small parts", "Fasteners_And_Small_Parts",
         "NVIDIA SimReady `factory_` bolts M4-M20, `hardware_` brackets and `screw_`",
         f"{facts['simready_stored_by_group'].get('factory', 0) + facts['simready_stored_by_group'].get('hardware', 0) + facts['simready_stored_by_group'].get('screw', 0)} stored"),
        ("AC compressor", "HVAC_System",
         "the SimReady `hvac_` prefix is vent-system ducts only; no compressor in any approved source", "open"),
        ("Condenser", "HVAC_System", "no condenser in any approved source", "open"),
        ("Evaporator", "HVAC_System", "no evaporator in any approved source", "open"),
        ("Blower motor", "HVAC_System", "no blower motor in any approved source", "open"),
        ("Expansion valve", "HVAC_System", "no expansion valve in any approved source", "open"),
        ("CVT transmission", "Transmission_Components", "no CVT in any approved source", "open"),
        ("Torque converter", "Transmission_Components", "no torque converter in any approved source", "open"),
        ("Wiring harness", "Electrical_Components", "no wiring harness in any approved source; USDCraft's 'Cable Harness' is a deformable soft object, not a vehicle harness", "open"),
        ("EV inverter", "Electrical_Components", "no EV inverter in any approved source", "open"),
        ("OEM-specific components", "-", "no OEM part number or OEM-identified asset in any approved source", "open"),
    ]
    lines += md_table(["Group", "Category", "State of the search", "Result"], priority)

    lines += [
        "",
        "## Categories with no asset",
        "",
    ]
    lines += [f"- `{name}`" for name in empty_categories] or ["- None: every category folder holds at least one asset."]

    lines += [
        "",
        "## What the SimReady scan found, group by group",
        "",
        "Source: `data/discovery/missing_parts_candidates.json`. A candidate here is a file name from the",
        "directory listing. A file name is never evidence of a licence, a part number or a fitment.",
        "",
    ]
    if scan:
        lines += md_table(["Scan measure", "Value"], [
            ["GLB files in the mirror", scan.get("file_count")],
            ["Files under a mapped prefix", scan.get("mapped_prefix_count")],
            ["Files under an excluded prefix", scan.get("excluded_prefix_count")],
            ["Files under no mapped prefix", scan.get("unclassified_file_count")],
            ["Distinct unmapped prefixes", len(scan.get("unclassified_prefixes") or [])],
        ])
    else:
        lines += ["The scan output is missing: run `07_TOOLS_AND_CONVERSION/Intelligence/missing_parts_scan.py`."]
    lines += [""]
    if targets:
        lines += md_table(["Group", "Candidates", "Match rule"],
                          [[t.get("title"), t.get("candidate_count"), t.get("rule")] for t in targets])

    lines += [
        "",
        "## Unmapped prefixes that are automotive",
        "",
        "The scan leaves every prefix the plan does not map unclassified. The automotive ones are listed",
        "here with what they turned out to be, so a prefix is never silently ignored:",
        "",
    ]
    automotive_groups = {
        "carframe": "the assembled car frame, mapped to chassis by the Phase 5 plan",
        "engineassembly": "V6, V8, V12 and electric engine assemblies, mapped to engine",
        "wheelassembly": "wheel and tyre assemblies, mapped to wheels",
        "engine": "engine gaskets, mapped to engine",
        "steering": "steering-rack parts, mapped by prefix to steering",
        "factory": "workshop bolts M4-M20, mapped to fasteners",
        "hardware": "brackets, mapped to fasteners",
        "screw": "a screw, mapped to fasteners",
        "lighting": "lighting fixtures and mountings, not automotive: not mapped",
        "tiretool": "tyre-service tools, not parts of a vehicle: not mapped",
        "vehicle": "a forklift, not an automotive component: not mapped",
        "climate": "shop heaters and fans, not vehicle HVAC: not mapped",
        "extrusion": "aluminium profile stock, not an automotive part: not mapped",
        "structure": "structural beams, not an automotive part: not mapped",
    }
    rows = []
    for entry in facts["unclassified_prefixes"]:
        prefix = str(entry.get("prefix") or "").lower()
        if prefix in automotive_groups:
            rows.append([f"`{prefix}`", entry.get("count"), entry.get("bytes"), automotive_groups[prefix]])
    lines += md_table(["Prefix", "Files", "Bytes", "Decision"], rows) if rows else ["- None recorded."]

    lines += [
        "",
        "## Industrial assets never classified as automotive",
        "",
        "`vehicleSupport_`, `serviceTool_`, `testingTool_`, `handTool_`, `powertool_`, `equipment_` and",
        "`pallet_` hold garage stands, service machines, workshop tools and logistics equipment. They",
        "support automotive work; they are not automotive parts. They are excluded, and no count in this",
        "repository includes them.",
        "",
        "## Next step for any gap",
        "",
        "1. A source must state a redistribution-permitting licence for the specific asset.",
        "2. The file is downloaded through an acquisition plan entry, with its budget and its per-file cap.",
        "3. SHA-256, geometry validation and the duplicate check run before it is stored.",
        "4. Only then is the asset counted, and only then does it get a compatibility state - which stays C",
        "   unless an OEM part number or a fitment document names it.",
        "",
    ]
    write_text(REPORTS / "MISSING_ASSETS_REPORT.md", "\n".join(lines))


def write_viewer_comparison_report(assets: list[dict]) -> None:
    """The viewer and its comparison mode, as the brief's report list requires."""
    total = len(assets)
    components = sum(1 for a in assets if a.get("asset_type") == "component")
    lines = [
        "# Viewer and comparison report",
        "",
        "`viewer/index.html` is one page: the sidebar (filters, manufacturer tree, asset list) and",
        "the 3D viewport with its HUD. Nothing here is a claim that the viewer rendered without",
        "error: the checks that ran are named at the end.",
        "",
        "## Comparison mode",
        "",
        "- Two stored assets are loaded into one scene at a shared scale and placed side by side.",
        "- One camera and one orbit control, so rotation and zoom stay synchronised.",
        "- The panel compares, row by row, with `null` where a field has no value:",
        "",
    ]
    lines += md_table(["Compared field", "Where it comes from"], [
        ["Asset id, name, category, subcategory", "`ASSET_INDEX.json` and `data/components/<Category>.json`"],
        ["World size in metres", "the loaded GLB, measured from the scene (Box3), not the accessor bounds"],
        ["Documented dimensions", "the component record's `technical_accuracy.known_dimensions`"],
        ["Triangles, meshes, materials, textures", "counted from the loaded GLB as it renders"],
        ["Accuracy class, scale confidence, geometry source", "the derived component record"],
        ["Licence and attribution required", "`metadata.json`"],
        ["Compatibility state and evidence", "`data/components/<Category>.json` (state A, B or C)"],
        ["OEM, alternative and superseded part numbers", "the accepted OEM cross-reference entry, `null` when none"],
        ["Metadata available, source", "`metadata.json` presence and the source URL"],
    ])
    lines += [
        "",
        "**The comparison states its own limit in the panel:** `Visual comparison only - not an",
        "interchangeability or fitment claim.` Two parts that look alike are not therefore",
        "interchangeable, and a matching bounding box is not a fitment. No comparison result sets or",
        "changes a compatibility state; only an evidence-backed OEM cross-reference entry does that.",
        "",
        "## The shareable link",
        "",
        "The filters are written into the page URL as they change and restored on load:",
        "",
        "`?brand=`, `?vehicle=`, `?year=`, `?category=`, `?accuracy=`, `?licence=`,",
        "`?compatibility=`, `?part=` (the search text), `?asset=`, `?tab=` (compare or assemblies).",
        "`?compat=` is still read when a link uses it, and `?q=` still works in place of `?part=`.",
        "A copy-link button copies the current URL.",
        "",
        "## The rest of the page",
        "",
        "| Area | Behaviour |",
        "| --- | --- |",
        "| Filters | manufacturer, vehicle, year, category, accuracy, licence, compatibility state, search text |",
        "| Manufacturer tree | manufacturer -> vehicle model -> component categories -> components, from `data/hierarchy/index.json`; a node with no stored data shows an empty state, selecting a node filters the list |",
        "| X-Ray | opacity slider over the loaded materials |",
        "| Part pick | raycast on click, the picked mesh is highlighted and named |",
        "| Exploded view | slider over the assembly record from `data/exploded/index.json`, labelled as a computed visualisation |",
        "| Compatibility panel | state badge, confidence, OEM and alternative part numbers, compatible vehicles, evidence |",
        "| Iranian-market panel | the 21 Iranian vehicles from `data/iran_vehicles/index.json` |",
        "| Mobile layout | single column, scrollable sidebar, touch-sized controls |",
        "",
        f"The list and the compare picker cover {total} stored assets, {components} of them components;",
        "a whole vehicle can be compared with a component, which is how a generic stand-in is judged",
        "against a real model.",
        "",
        "## What was checked, and what was not",
        "",
        "- The report data the viewer reads (`ASSET_INDEX.json`, `data/hierarchy`, `data/vehicles`,",
        "  `data/compatibility`, `data/exploded`, `data/iran_vehicles`, `data/components`) is validated",
        "  by `07_TOOLS_AND_CONVERSION/Intelligence/validate_intelligence.py` and",
        "  `07_TOOLS_AND_CONVERSION/Validation/validate_repo.py` on every push.",
        "- The viewer itself is checked by loading it in a browser and reading",
        "  `window.__viewerState` and `window.__viewerApi`; a claim about how a particular page",
        "  rendered belongs in the changelog or commit message where that check was made, not here.",
        "",
    ]
    write_text(REPORTS / "VIEWER_COMPARISON_REPORT.md", "\n".join(lines))


def write_attribution_file(assets: list[dict]) -> None:
    """Regenerate LICENSE-ATTRIBUTION.txt from the asset metadata.

    Every CC BY asset is listed under its source, with its creator, its licence
    and its source URL, so no stored CC BY asset exists without an attribution
    record. An asset that requires attribution but states no creator is written as
    needing review rather than being left out.
    """
    needing = sorted((a for a in assets if attribution_required_of(a)),
                     key=lambda a: str(a.get("asset_id")))
    cc0 = sum(1 for a in assets if str(a.get("license_type")) == "CC0-1.0")
    nvidia = [a for a in needing if "nvidia" in attribution_text_of(a).lower()]
    lines = [
        "GLOBAL AUTOMOTIVE 3D ASSETS - ATTRIBUTION",
        "=========================================",
        "",
        "Generated by 07_TOOLS_AND_CONVERSION/Intelligence/build_phase5.py from every stored asset's",
        "metadata.json. Do not edit by hand: change the asset's metadata.json and rebuild.",
        "",
        f"Stored assets: {len(assets)}",
        f"Assets requiring attribution: {len(needing)}",
        f"Assets under CC0 1.0 (no attribution required): {cc0}",
        "",
        "The 3D assets keep their own licence, stated per asset below. The repository's tooling",
        "(.github/, 07_TOOLS_AND_CONVERSION/) is MIT; its documentation, catalog and metadata are",
        "CC BY 4.0. See LICENSE.",
        "",
    ]
    if nvidia:
        lines += [
            f"NVIDIA SimReady assets: {len(nvidia)} stored, all CC BY 4.0.",
            "",
            "Required attribution for every NVIDIA SimReady asset:",
            "",
            "  Model by NVIDIA, from NVIDIA SimReady, licensed CC BY 4.0",
            "  (https://creativecommons.org/licenses/by/4.0/). GLB conversion by CodePawl",
            "  (https://huggingface.co/datasets/codepawl/simready-glb).",
            "",
        ]
    lines += ["-" * 78, ""]
    if not needing:
        lines += ["No stored asset requires attribution.", ""]
    else:
        by_creator: dict[str, list[dict]] = {}
        for asset in needing:
            by_creator.setdefault(author_of(asset) or "NOT RECORDED - needs review", []).append(asset)
        for creator in sorted(by_creator):
            group = by_creator[creator]
            lines += [f"{creator}", f"  assets: {len(group)}", ""]
            for asset in group:
                lines += [
                    f"  - {asset.get('asset_id')}",
                    f"      {asset.get('component_name') or asset.get('vehicle_model') or '(unnamed)'}",
                    f"      licence {asset.get('license_type')} - {asset.get('source_url') or '(no source URL recorded)'}",
                    f"      metadata: {asset.get('metadata_path')}",
                ]
            lines.append("")
    lines += [
        "-" * 78,
        "",
        "Assets under CC0 1.0 are dedicated to the public domain and carry no attribution condition.",
        "Their source and creator are still recorded in each asset's metadata.json.",
        "",
    ]
    write_text(ROOT / "LICENSE-ATTRIBUTION.txt", "\n".join(lines))


if __name__ == "__main__":
    raise SystemExit(main())
