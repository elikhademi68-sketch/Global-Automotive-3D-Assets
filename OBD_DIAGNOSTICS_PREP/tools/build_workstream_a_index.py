#!/usr/bin/env python3
"""Build the full Workstream A diagnostic asset index from existing metadata.json files.

Standard library only. Reads (never writes) the existing asset metadata and writes a
new JSON file next to the priority index by default:

    python3 OBD_DIAGNOSTICS_PREP/tools/build_workstream_a_index.py

The output repeats the existing asset metadata values verbatim (source URL, creator,
licence, format, dimensions, SHA-256, validation status, compatibility state). It
does not download, hash or validate any file and does not modify any existing path.

Discovered candidates are copied unchanged from the committed priority index; they
remain acquisition_status=discovered_only and are never counted as acquired.
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
WORKSTREAM_DIR = ROOT / "OBD_DIAGNOSTICS_PREP"
DEFAULT_SOURCE_INDEX = WORKSTREAM_DIR / "data" / "workstream_a" / "asset_index.json"
DEFAULT_OUTPUT = WORKSTREAM_DIR / "data" / "workstream_a" / "asset_index.full.json"

# group id -> (repo categories, metadata roots to scan)
GROUPS = {
    "complete_vehicles": (
        ["Complete_Vehicles"],
        ["05_GLB_ASSETS/Complete_Vehicles"],
    ),
    "engine_and_transmission": (
        ["Engine_Components", "Transmission_Components"],
        [
            "03_GENERIC_AUTOMOTIVE_COMPONENTS/Engine_Components",
            "03_GENERIC_AUTOMOTIVE_COMPONENTS/Transmission_Components",
        ],
    ),
    "sensors_ecu_electrical": (
        ["Sensors_And_Electronics", "Electrical_Components"],
        [
            "03_GENERIC_AUTOMOTIVE_COMPONENTS/Sensors_And_Electronics",
            "03_GENERIC_AUTOMOTIVE_COMPONENTS/Electrical_Components",
        ],
    ),
    "fuel_ignition_cooling": (
        ["Fuel_System", "Cooling_System"],
        [
            "03_GENERIC_AUTOMOTIVE_COMPONENTS/Fuel_System",
            "03_GENERIC_AUTOMOTIVE_COMPONENTS/Cooling_System",
        ],
    ),
    "brake_suspension": (
        ["Braking_Components", "Suspension_Components"],
        [
            "03_GENERIC_AUTOMOTIVE_COMPONENTS/Braking_Components",
            "03_GENERIC_AUTOMOTIVE_COMPONENTS/Suspension_Components",
        ],
    ),
}

COMPONENT_CATEGORIES = {
    "Engine_Components",
    "Transmission_Components",
    "Sensors_And_Electronics",
    "Fuel_System",
    "Cooling_System",
    "Braking_Components",
    "Suspension_Components",
    "Electrical_Components",
}


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def record_from_metadata(meta_path: Path) -> dict[str, Any] | None:
    try:
        meta = read_json(meta_path)
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(meta, dict) or not meta.get("asset_id"):
        return None
    category = meta.get("component_category")
    # For complete vehicles under 05_GLB_ASSETS, component_category is Complete_Vehicles.
    if category not in COMPONENT_CATEGORIES and category != "Complete_Vehicles":
        return None
    units = meta.get("units_and_dimensions") or {}
    dimensions = {
        "units": units.get("units"),
        "documented_dimensions": units.get("documented_dimensions_m") or units.get("dimensions_m"),
        "bbox_model_units": {
            "min": units.get("bbox_min_model_units"),
            "max": units.get("bbox_max_model_units"),
            "quantized_bounds": bool(
                isinstance(units.get("bbox_min_model_units"), list)
                and any(isinstance(v, (int, float)) and abs(v) > 100 for v in units.get("bbox_min_model_units") or [])
            ),
        },
        "note": units.get("note"),
    }
    return {
        "asset_id": meta.get("asset_id"),
        "name": meta.get("asset_name") or meta.get("component_name"),
        "category": category,
        "acquisition_status": "acquired_existing_in_repo",
        "source_url": meta.get("source_url"),
        "creator": meta.get("author"),
        "licence": meta.get("license_type"),
        "licence_url": meta.get("license_url"),
        "file_format": meta.get("original_file_format") or meta.get("original_format_in_source"),
        "dimensions_and_scale": dimensions,
        "sha256": meta.get("sha256"),
        "validation_status": meta.get("validation_status"),
        "accuracy_class": meta.get("accuracy_class"),
        "compatibility_state": (meta.get("compatibility") or {}).get("state") or meta.get("compatibility_state"),
        "compatible_vehicles": meta.get("compatible_vehicles") or meta.get("vehicle_model") and [meta.get("vehicle_model")] or [],
        "local_path": meta.get("local_path"),
        "metadata_path": rel(meta_path),
        "notes": "; ".join(meta.get("notes") or []) if isinstance(meta.get("notes"), list) else (meta.get("notes") or ""),
    }


def scan() -> tuple[dict[str, list[dict[str, Any]]], list[str]]:
    indexed: dict[str, list[dict[str, Any]]] = {group: [] for group in GROUPS}
    warnings: list[str] = []
    seen: set[str] = set()
    for group, (_cats, roots) in GROUPS.items():
        for root_rel in roots:
            root = ROOT / root_rel
            if not root.is_dir():
                warnings.append(f"missing metadata root: {root_rel}")
                continue
            for meta_path in sorted(root.rglob("metadata.json")):
                if meta_path.parent == root:
                    continue
                record = record_from_metadata(meta_path)
                if record is None or record["asset_id"] in seen:
                    continue
                seen.add(record["asset_id"])
                # Spark plugs and air filters stay in engine_and_transmission; they
                # are not double-counted in the fuel/cooling group.
                indexed[group].append(record)
    return indexed, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-index", type=Path, default=DEFAULT_SOURCE_INDEX)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    indexed, warnings = scan()
    source = {}
    if args.source_index.is_file():
        source = read_json(args.source_index)
    discovered = source.get("discovered_candidates", []) if isinstance(source, dict) else []

    acq = [record for records in indexed.values() for record in records]
    output = {
        "schema_version": "1.0",
        "workstream": "obd-ai-diagnostics-preparation",
        "workstream_id": "workstream_a",
        "generated_by": "OBD_DIAGNOSTICS_PREP/tools/build_workstream_a_index.py",
        "generated_on": date.today().isoformat(),
        "evidence_date": source.get("evidence_date") if isinstance(source, dict) else None,
        "note": "Full index generated from committed metadata.json files. Values are copied, not re-hashed. Discovered candidates are copied from the priority index and are not acquired assets. Groups are non-overlapping: ignition parts (spark plugs) and air filters are counted in engine_and_transmission, not in fuel_ignition_cooling.",
        "counts": {
            "acquired_existing_in_repo": len(acq),
            "by_group": {group: len(records) for group, records in indexed.items()},
            "discovered_candidates": len(discovered),
            "candidates_acquired_by_this_workstream": 0,
        },
        "warnings": warnings,
        "groups": {
            group: {
                "repo_categories": list(cats),
                "stored_asset_count": len(indexed[group]),
                "assets": indexed[group],
            }
            for group, (cats, _roots) in GROUPS.items()
        },
        "discovered_candidates": discovered,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    try:
        out_display = rel(args.output)
    except ValueError:
        out_display = str(args.output)
    print(f"wrote {out_display}: {len(acq)} acquired existing assets, {len(discovered)} discovered candidates")
    for warning in warnings:
        print(f"warning: {warning}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
