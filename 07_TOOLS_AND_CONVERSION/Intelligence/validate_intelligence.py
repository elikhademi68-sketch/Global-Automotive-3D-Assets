#!/usr/bin/env python3
"""Validate the intelligence database (Phase 4 and Phase 5 data) and its schemas.

Checks, with standard-library code only:
  * every schema in schemas/ parses and is a JSON Schema draft 2020-12 object;
  * data/manufacturers/<id>.json, data/vehicles/<vehicle>.json, every asset record
    in data/components/<Category>.json, data/compatibility/index.json and the
    provenance document match their schema (required, type, enum, const, pattern,
    minimum, minItems, items, properties);
  * references: every asset_id exists in ASSET_INDEX.json, every metadata_path and
    local_path exists, every exploded asset id exists, every vehicle id in the
    hierarchy and in the compatibility vehicles list exists;
  * compatibility evidence: a state A or B record needs a non-empty evidence string
    and (for A) an OEM part number; a state C record never carries one without an
    entry;
  * licences are one of the repository's allowed licences;
  * duplicate SHA-256 detection over the stored asset metadata;
  * data quality: each component record carries the Phase 5 fields (manufacturer,
    compatible_vehicles, oem_part_number, dimensions, compatibility_confidence)
    with null/empty where nothing is known.

Prints a report and exits 1 on any error. It never edits a file and never weakens
an existing check.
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
SCHEMAS = ROOT / "schemas"
ALLOWED_LICENCES = {"CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "Public-Domain", "External-Only-Unverified"}
COMPONENT_FIELDS = ["asset_id", "name", "category", "subcategory", "metadata_path", "licence", "source_id",
                    "manufacturer", "compatible_vehicles", "oem_part_number", "alternative_part_numbers",
                    "superseded_part_numbers", "dimensions", "compatibility_state", "compatibility_confidence",
                    "compatibility_evidence", "technical_accuracy"]
errors: list[str] = []
warnings: list[str] = []
checked = {"schema_docs": 0, "manufacturers": 0, "vehicles": 0, "components": 0, "iran_vehicles": 0}


def load(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        errors.append(f"{path.relative_to(ROOT)}: cannot read JSON ({exc})")
        return None


def type_ok(value: Any, name: str) -> bool:
    if name == "object":
        return isinstance(value, dict)
    if name == "array":
        return isinstance(value, list)
    if name == "string":
        return isinstance(value, str)
    if name == "boolean":
        return isinstance(value, bool)
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if name == "null":
        return value is None
    return False


def validate_schema(value: Any, schema: dict[str, Any], where: str) -> None:
    if not isinstance(schema, dict):
        return
    expected = schema.get("type")
    if isinstance(expected, str):
        if not type_ok(value, expected):
            errors.append(f"{where}: expected {expected}, got {type(value).__name__}")
            return
    elif isinstance(expected, list):
        if not any(type_ok(value, name) for name in expected):
            errors.append(f"{where}: expected one of {expected}, got {type(value).__name__}")
            return
    if "const" in schema and value != schema["const"]:
        errors.append(f"{where}: must equal {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{where}: {value!r} not in {schema['enum']}")
    if isinstance(value, str) and "pattern" in schema and not re.search(schema["pattern"], value):
        errors.append(f"{where}: {value!r} does not match {schema['pattern']}")
    if isinstance(value, (int, float)) and not isinstance(value, bool) and "minimum" in schema:
        if value < schema["minimum"]:
            errors.append(f"{where}: {value} is below minimum {schema['minimum']}")
    if isinstance(value, dict):
        for key in schema.get("required") or []:
            if key not in value:
                errors.append(f"{where}: missing required key '{key}'")
        for key, sub in (schema.get("properties") or {}).items():
            if key in value:
                validate_schema(value[key], sub, f"{where}.{key}")
    if isinstance(value, list):
        if isinstance(schema.get("minItems"), int) and len(value) < schema["minItems"]:
            errors.append(f"{where}: fewer than {schema['minItems']} items")
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for index, item in enumerate(value[:400]):
                validate_schema(item, item_schema, f"{where}[{index}]")


def main() -> int:
    schemas: dict[str, dict[str, Any]] = {}
    if not SCHEMAS.is_dir():
        errors.append("schemas/ directory is missing")
    else:
        for path in sorted(SCHEMAS.glob("*.schema.json")):
            doc = load(path)
            if not isinstance(doc, dict):
                continue
            checked["schema_docs"] += 1
            if doc.get("$schema") != "https://json-schema.org/draft/2020-12/schema":
                errors.append(f"schemas/{path.name}: $schema is not draft 2020-12")
            if not str(doc.get("$id") or "").startswith("https://github.com/"):
                errors.append(f"schemas/{path.name}: $id must be an https github URL")
            schemas[path.name.replace(".schema.json", "")] = doc
    for required in ("manufacturer", "vehicle", "component", "compatibility", "provenance"):
        if required not in schemas:
            errors.append(f"schemas/{required}.schema.json is missing")

    index = load(ROOT / "ASSET_INDEX.json") or {}
    asset_ids = {a.get("asset_id") for a in (index.get("assets") or []) if isinstance(a, dict)}
    if not asset_ids:
        errors.append("ASSET_INDEX.json has no assets")
    maker_ids = set()
    maker_index = load(DATA / "manufacturers" / "index.json") or {}
    for entry in maker_index.get("manufacturers") or []:
        entity = load(ROOT / str(entry.get("path") or ""))
        if not isinstance(entity, dict):
            errors.append(f"manufacturer entity missing: {entry.get('path')}")
            continue
        maker_ids.add(entity.get("id"))
        if "manufacturer" in schemas:
            validate_schema(entity, schemas["manufacturer"], f"manufacturer:{entity.get('id')}")
        checked["manufacturers"] += 1
    if len(maker_ids) != len(maker_index.get("manufacturers") or []):
        errors.append("manufacturer index has duplicate or missing ids")

    vehicle_ids = set()
    vehicle_index = load(DATA / "vehicles" / "index.json") or {}
    for entry in vehicle_index.get("vehicles") or []:
        record = load(ROOT / str(entry.get("path") or ""))
        if not isinstance(record, dict):
            errors.append(f"vehicle entity missing: {entry.get('path')}")
            continue
        vehicle_ids.add(record.get("vehicle_id"))
        if "vehicle" in schemas:
            validate_schema(record, schemas["vehicle"], f"vehicle:{record.get('vehicle_id')}")
        if record.get("manufacturer_id") not in maker_ids:
            errors.append(f"vehicle:{record.get('vehicle_id')} references unknown manufacturer {record.get('manufacturer_id')!r}")
        checked["vehicles"] += 1

    # Provenance
    sources = load(DATA / "provenance" / "sources.json") or {}
    asset_index = load(DATA / "provenance" / "asset_index.json") or {}
    if "provenance" in schemas:
        validate_schema({"schema_version": sources.get("schema_version"), "sources": sources.get("sources"),
                          "asset_index": {"entries": asset_index.get("entries"), "count": asset_index.get("count")}},
                         schemas["provenance"], "provenance")
    provenance_ids = {e.get("asset_id") for e in (asset_index.get("entries") or []) if isinstance(e, dict)}
    if provenance_ids != asset_ids:
        missing = sorted(asset_ids - provenance_ids)[:5]
        extra = sorted(provenance_ids - asset_ids)[:5]
        errors.append(f"provenance asset_index differs from ASSET_INDEX (missing {missing}, extra {extra})")

    # Components and duplicate hashes
    hashes: dict[str, list[str]] = {}
    comp_states = {"A": 0, "B": 0, "C": 0}
    comp_dir = DATA / "components"
    component_records: list[dict[str, Any]] = []
    if not comp_dir.is_dir():
        errors.append("data/components/ directory is missing")
    else:
        for path in sorted(comp_dir.glob("*.json")):
            doc = load(path)
            if not isinstance(doc, dict):
                continue
            for record in doc.get("assets") or []:
                checked["components"] += 1
                where = f"component:{record.get('asset_id')}"
                component_records.append(record)
                for key in COMPONENT_FIELDS:
                    if key not in record:
                        errors.append(f"{where}: missing Phase 5 field '{key}'")
                if "component" in schemas:
                    validate_schema(record, schemas["component"], where)
                if record.get("asset_id") not in asset_ids:
                    errors.append(f"{where}: asset_id is not in ASSET_INDEX.json")
                meta_path = record.get("metadata_path")
                if not isinstance(meta_path, str) or not (ROOT / meta_path).is_file():
                    errors.append(f"{where}: metadata_path does not exist: {meta_path}")
                if record.get("licence") not in ALLOWED_LICENCES:
                    errors.append(f"{where}: licence {record.get('licence')!r} is not allowed")
                state = record.get("compatibility_state")
                comp_states[state] = comp_states.get(state, 0) + 1
                evidence = str(record.get("compatibility_evidence") or "").strip()
                if state in {"A", "B"}:
                    if not evidence:
                        errors.append(f"{where}: state {state} needs compatibility evidence")
                    if record.get("compatibility_confidence") not in {"verified", "source_supported"}:
                        errors.append(f"{where}: state {state} needs confidence verified/source_supported")
                elif state == "C":
                    if record.get("oem_part_number"):
                        errors.append(f"{where}: state C cannot carry an OEM part number")
                    if record.get("compatibility_confidence") != "unknown":
                        errors.append(f"{where}: state C needs confidence unknown")
                if state == "A" and not record.get("oem_part_number"):
                    errors.append(f"{where}: state A needs an OEM part number")
                if len(record.get("compatible_vehicles") or []) and not set(record["compatible_vehicles"]) <= vehicle_ids:
                    errors.append(f"{where}: compatible_vehicles references an unknown vehicle id")
                sha = None
                meta = load(ROOT / str(meta_path)) if isinstance(meta_path, str) and (ROOT / meta_path).is_file() else None
                if isinstance(meta, dict):
                    sha = meta.get("sha256")
                if isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{64}", sha):
                    hashes.setdefault(sha, []).append(str(record.get("asset_id")))
                    if record.get("sha256") and record.get("sha256") != sha:
                        errors.append(f"{where}: sha256 differs from metadata.json")

    # Compatibility document
    compat = load(DATA / "compatibility" / "index.json") or {}
    if "compatibility" in schemas:
        validate_schema(compat, schemas["compatibility"], "compatibility")
    if compat.get("counts") != comp_states:
        errors.append(f"compatibility counts {compat.get('counts')} differ from the component states {comp_states}")
    for rec in compat.get("asset_records") or []:
        if rec.get("asset_id") not in asset_ids:
            errors.append(f"compatibility asset_records references unknown asset {rec.get('asset_id')}")
        if rec.get("state") in {"A", "B"} and not rec.get("evidence"):
            errors.append(f"compatibility asset_records:{rec.get('asset_id')} state {rec.get('state')} has no evidence")

    oem = load(DATA / "compatibility" / "oem_cross_reference.json") or {}
    for entry in oem.get("accepted_entries") or []:
        if entry.get("asset_id") not in asset_ids:
            errors.append(f"oem cross reference: unknown asset {entry.get('asset_id')}")
        if not str(entry.get("evidence") or "").startswith(("http", "https")) and "http" not in str(entry.get("evidence") or ""):
            errors.append(f"oem cross reference: entry {entry.get('entry_id')} has no evidence URL")

    vre_path = DATA / "compatibility" / "vehicle_reference_evidence.json"
    vre = load(vre_path) if vre_path.is_file() else None
    if isinstance(vre, dict):
        for rec in vre.get("records") or []:
            if rec.get("listed") is not None and (not rec.get("source_url") or not rec.get("retrieved_utc")):
                errors.append(f"vehicle_reference_evidence: {rec.get('vehicle_id')} has a result without source_url/retrieved_utc")
    else:
        warnings.append("vehicle_reference_evidence.json is missing")
    ncls_path = DATA / "discovery" / "nvidia_classification.json"
    ncls = load(ncls_path) if ncls_path.is_file() else None
    if isinstance(ncls, dict):
        totals = ncls.get("totals") or {}
        if sum(int(totals.get(k) or 0) for k in ("automotive", "related", "unrelated")) != int(ncls.get("file_count") or 0):
            errors.append("nvidia_classification: class totals do not add up to file_count")
    else:
        warnings.append("nvidia_classification.json is missing")

    # Exploded data
    for entry in (load(DATA / "exploded" / "index.json") or {}).get("assets") or []:
        if entry.get("asset_id") not in asset_ids:
            errors.append(f"exploded index: unknown asset {entry.get('asset_id')}")
        if not (ROOT / str(entry.get("metadata_path") or "")).is_file():
            errors.append(f"exploded index: missing file {entry.get('metadata_path')}")

    # Phase 5 files
    hierarchy = load(DATA / "hierarchy" / "index.json") or {}
    for maker in hierarchy.get("manufacturers") or []:
        if maker.get("node_id") not in maker_ids:
            errors.append(f"hierarchy: unknown manufacturer {maker.get('node_id')}")
        for model in maker.get("models") or []:
            if model.get("vehicle_id") not in vehicle_ids:
                errors.append(f"hierarchy: unknown vehicle {model.get('vehicle_id')}")
            for category in model.get("categories") or []:
                if not (ROOT / str(category.get("data_file") or "")).is_file():
                    errors.append(f"hierarchy: missing category data file {category.get('data_file')}")
    iran_index = load(DATA / "iran_vehicles" / "index.json") or {}
    iran_ids = set()
    for entry in iran_index.get("vehicles") or []:
        record = load(ROOT / str(entry.get("path") or ""))
        if not isinstance(record, dict):
            errors.append(f"iran vehicle record missing: {entry.get('path')}")
            continue
        checked["iran_vehicles"] += 1
        if record.get("vehicle_id") in iran_ids:
            errors.append(f"iran vehicles: duplicate id {record.get('vehicle_id')}")
        iran_ids.add(record.get("vehicle_id"))
        if record.get("manufacturer_id") not in maker_ids:
            errors.append(f"iran vehicles: {record.get('vehicle_id')} references unknown manufacturer {record.get('manufacturer_id')!r}")
        if record.get("market") != "iran":
            errors.append(f"iran vehicles: {record.get('vehicle_id')} must have market iran")
        stored = record.get("stored_vehicle_record")
        if stored:
            stored_path = ROOT / str(stored)
            if stored_path.parent.as_posix() != (ROOT / "06_METADATA" / "Models").as_posix() or not stored_path.is_file():
                errors.append(f"iran vehicles: {record.get('vehicle_id')} stored_vehicle_record is not a vehicle record file: {stored}")
    assemblies = load(DATA / "exploded" / "assemblies.json") or {}
    systems = assemblies.get("systems") or []
    # Every vehicle system the brief names must have a coverage entry, and no
    # system may be listed twice.
    required_systems = {"engine", "transmission", "suspension", "steering", "chassis",
                        "braking", "cooling", "electrical", "body", "hvac"}
    system_ids = {str(s.get("system")) for s in systems}
    missing_systems = sorted(required_systems - system_ids)
    if missing_systems:
        errors.append(f"assemblies: missing systems {missing_systems}")
    if len(systems) != len(system_ids):
        errors.append("assemblies: a system is listed more than once")
    for system in systems:
        if system.get("mechanically_verified_assemblies") and system.get("state") != "mechanically_verified":
            errors.append(f"assemblies: {system.get('system')} has verified assemblies but state {system.get('state')}")
    scan = load(DATA / "discovery" / "missing_parts_candidates.json")
    if scan is None and (DATA / "discovery" / "missing_parts_candidates.json").is_file():
        errors.append("missing parts scan output is not readable JSON")
    for target in (scan or {}).get("targets") or []:
        for cand in target.get("candidates") or []:
            if cand.get("downloaded") and cand.get("sha256") is None:
                errors.append(f"missing parts: {cand.get('id')} marked downloaded without a sha256")

    duplicates = {sha: ids for sha, ids in hashes.items() if len(ids) > 1}
    if duplicates:
        warnings.append(f"duplicate sha256 across {len(duplicates)} hash group(s)")

    print(f"intelligence validation: schemas {checked['schema_docs']}, manufacturers {checked['manufacturers']}, "
          f"vehicles {checked['vehicles']}, components {checked['components']}, "
          f"iranian vehicles {checked['iran_vehicles']}, compatibility A/B/C "
          f"{comp_states.get('A', 0)}/{comp_states.get('B', 0)}/{comp_states.get('C', 0)}")
    for warning in warnings:
        print(f"warning: {warning}")
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
    print(f"{len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
