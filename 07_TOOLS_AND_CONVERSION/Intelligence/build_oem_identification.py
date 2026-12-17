#!/usr/bin/env python3
"""Build the OEM identification records (Phase 5.2, Workstream D).

Today no stored asset carries an OEM part number: the Phase 5 OEM cross-reference
drop is empty because no public parts catalogue was searched or licensed.  This
builder writes a complete, normalized identification record for every asset and
marks what is known and what is not:

  * an accepted cross-reference entry with a part number makes the identification
    CONFIRMED (state A) and one with a fitment statement HIGH_CONFIDENCE (state B);
  * a brand field in metadata.json that resolves to a curated manufacturer is
    POSSIBLE - a manufacturer identity, never a part number;
  * everything else is UNKNOWN.

Every identification carries its source, evidence, confidence, verification
status, timestamp (the asset's own recorded date, never a wall clock) and the
applicable vehicle information when a source states it.  When no evidence exists
the field stays null.  No part number is invented and none is inferred from the
part's name, its geometry or visual similarity.

Writes:
    data/oem/identifications.json   the full record per asset
    data/oem/index.json             counts + the compact per-asset record the viewer reads
    reports/phase5_2/OEM_IDENTIFICATION_REPORT.md
Deterministic and idempotent.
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

GENERATED_BY = "07_TOOLS_AND_CONVERSION/Intelligence/build_oem_identification.py"
CATALOG_PATH = HERE / "manufacturer_catalog.json"
OEM_DROP_PATH = HERE / "oem_cross_reference.json"
IDENTIFICATIONS_PATH = DATA / "oem" / "identifications.json"
INDEX_PATH = DATA / "oem" / "index.json"

CONFIDENCE_LEVELS: dict[str, str] = {
    "CONFIRMED": "An accepted OEM cross-reference entry names the part number, the vehicle application, an https evidence "
                 "URL and an evidence date (compatibility state A).",
    "HIGH_CONFIDENCE": "An accepted entry names a fitment statement and its evidence, without an OEM part number (state B).",
    "POSSIBLE": "A recorded metadata field (the brand) resolves to a curated manufacturer, or an entry names only the "
                "manufacturer. An identity, not a part number.",
    "UNKNOWN": "No evidence-backed identification exists; every field stays null.",
}
RULES = [
    "D1_part_number_from_entry: an OEM part number is recorded only from an accepted cross-reference entry.",
    "D2_fitment_from_entry: a vehicle application is recorded only from an accepted entry's vehicle ids.",
    "D3_brand_field: a brand field that resolves to a curated manufacturer is a POSSIBLE manufacturer identity only.",
    "D4_unbranded: the brand field 'Unbranded' states that the source names no brand; the brand stays null.",
    "D5_null_when_unknown: a field with no evidence stays null (or an empty list for a list field).",
    "D6_no_visual_inference: visual similarity, geometry, bounding box and part name never produce an identification.",
    "D7_timestamp: recorded_at is the asset's own metadata date_added, never a build timestamp.",
]
FIELDS = ["asset_id", "asset_type", "component_category", "subcategory", "identifications", "confidence",
          "verification_status", "source", "evidence", "recorded_at"]
IDENTIFICATION_FIELDS = ["oem_part_number", "manufacturer_id", "brand", "vehicle_model", "model_year",
                         "engine_variant", "transmission_variant", "component_category", "interchange_references",
                         "supplier_reference", "applicable_vehicles"]
UNBRANDED = {"unbranded", ""}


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


def manufacturer_lookup(catalog: dict[str, Any]) -> dict[str, str]:
    lookup: dict[str, str] = {}
    for maker in catalog.get("manufacturers") or []:
        lookup[str(maker.get("name") or "").lower()] = str(maker.get("id"))
        lookup[str(maker.get("id") or "").replace("_", " ")] = str(maker.get("id"))
    for maker_id, aliases in (catalog.get("brand_alias_map") or {}).items():
        for alias in aliases:
            lookup[str(alias).lower()] = str(maker_id)
    lookup.update({"ikco": "iran_khodro", "iran khodro (ikco)": "iran_khodro",
                   "mercedes": "mercedes_benz", "citroën": "citroen", "citroen": "citroen"})
    return lookup


def build() -> dict[str, Any]:
    index = load_json(ROOT / "ASSET_INDEX.json") or {}
    assets = [a for a in (index.get("assets") or []) if isinstance(a, dict)]
    catalog = load_json(CATALOG_PATH) or {}
    lookup = manufacturer_lookup(catalog)
    accepted = {str(e.get("asset_id")): e for e in ((load_json(DATA / "compatibility" / "oem_cross_reference.json") or {}).get("accepted_entries") or []) if isinstance(e, dict)}
    drop_entries = {str(e.get("entry_id")): e for e in ((load_json(OEM_DROP_PATH) or {}).get("entries") or []) if isinstance(e, dict)}

    records: dict[str, Any] = {}
    compact: dict[str, Any] = {}
    by_confidence: dict[str, int] = defaultdict(int)
    by_manufacturer: dict[str, int] = defaultdict(int)
    with_part_number = 0
    with_manufacturer = 0
    with_vehicle_application = 0
    for asset in sorted(assets, key=lambda a: str(a.get("asset_id") or "")):
        asset_id = str(asset.get("asset_id") or "")
        meta = load_json(ROOT / str(asset.get("metadata_path") or "")) or {}
        brand_field = meta.get("brand")
        brand_raw = str(brand_field).strip() if brand_field is not None else ""
        recorded_at = meta.get("date_added") or meta.get("date_added_utc") or None
        entry = accepted.get(asset_id)
        source = str(asset.get("metadata_path") or "")
        oem_part_numbers: list[dict[str, Any]] = []
        manufacturer_ids: list[str] = []
        vehicle_ids: list[str] = []
        fitment_statement = None
        evidence_url = None
        evidence_date = None
        model_year = None
        engine_variant = None
        transmission_variant = None
        interchange_references: list[dict[str, Any]] = []
        supplier_reference = None
        if entry:
            raw_drop = drop_entries.get(str(entry.get("entry_id"))) or {}
            evidence_url = raw_drop.get("evidence_url")
            evidence_date = raw_drop.get("evidence_date")
            fitment_statement = raw_drop.get("fitment_statement")
            model_year = raw_drop.get("model_year")
            engine_variant = raw_drop.get("engine_code")
            transmission_variant = raw_drop.get("transmission_code")
            supplier_reference = raw_drop.get("supplier_reference")
            manufacturer_ids = [str(entry.get("manufacturer_id"))] if entry.get("manufacturer_id") else []
            vehicle_ids = [str(v) for v in (entry.get("vehicle_ids") or [])]
            primary = entry.get("oem_part_number")
            confidence = "CONFIRMED" if (entry.get("state") == "A" and primary) else "HIGH_CONFIDENCE"
            verification_status = "verified" if confidence == "CONFIRMED" else "source_supported"
            if primary:
                oem_part_numbers.append({"part_number": primary, "kind": "primary", "confidence": confidence,
                                         "verification_status": verification_status,
                                         "source": f"OEM cross-reference entry {entry.get('entry_id')}",
                                         "evidence": entry.get("evidence"), "evidence_url": evidence_url,
                                         "evidence_date": evidence_date, "recorded_at": evidence_date or recorded_at})
            for kind, numbers in (("alternative", entry.get("alternative_part_numbers") or []),
                                  ("superseded", entry.get("superseded_part_numbers") or [])):
                for number in numbers:
                    oem_part_numbers.append({"part_number": number, "kind": kind, "confidence": confidence,
                                             "verification_status": verification_status,
                                             "source": f"OEM cross-reference entry {entry.get('entry_id')}",
                                             "evidence": entry.get("evidence"), "evidence_url": evidence_url,
                                             "evidence_date": evidence_date, "recorded_at": evidence_date or recorded_at})
            source = f"data/compatibility/oem_cross_reference.json (entry {entry.get('entry_id')})"
            evidence = str(entry.get("evidence") or "")
        elif brand_raw and brand_raw.lower() not in UNBRANDED and brand_raw.lower() in lookup:
            manufacturer_ids = [lookup[brand_raw.lower()]]
            confidence = "POSSIBLE"
            verification_status = "unverified"
            evidence = (f"The asset's metadata.json brand field {brand_raw!r} names a curated manufacturer; no OEM part "
                        "number or fitment document is recorded.")
        else:
            confidence = "UNKNOWN"
            verification_status = "unverified"
            if brand_raw and brand_raw.lower() == "unbranded":
                evidence = ("No OEM part number or fitment document is recorded in this asset's metadata.json; its brand "
                            "field is recorded as 'Unbranded', which states that the source names no brand.")
            elif brand_raw:
                evidence = (f"No OEM part number or fitment document is recorded; the metadata.json brand field "
                            f"{brand_raw!r} resolves to no curated manufacturer.")
            else:
                evidence = "No OEM part number, fitment document or brand field is recorded in this asset's metadata.json."
        brand_value = brand_raw if (brand_raw and brand_raw.lower() not in UNBRANDED) else None
        identifications = {
            "oem_part_number": {"value": oem_part_numbers[0]["part_number"] if oem_part_numbers else None,
                                "all": [p["part_number"] for p in oem_part_numbers], "confidence": confidence},
            "manufacturer_id": {"value": manufacturer_ids[0] if manufacturer_ids else None, "all_ids": manufacturer_ids},
            "brand": {"value": brand_value, "recorded_field": brand_field},
            "vehicle_model": {"value": asset.get("vehicle_model")},
            "model_year": {"value": model_year},
            "engine_variant": {"value": engine_variant},
            "transmission_variant": {"value": transmission_variant},
            "component_category": {"value": asset.get("component_category")},
            "interchange_references": {"value": interchange_references},
            "supplier_reference": {"value": supplier_reference},
            "applicable_vehicles": {"vehicle_ids": vehicle_ids, "model_year": model_year, "engine_code": engine_variant,
                                    "transmission_code": transmission_variant, "fitment_statement": fitment_statement},
        }
        record = {
            "asset_id": asset_id,
            "asset_type": asset.get("asset_type"),
            "component_category": asset.get("component_category"),
            "identifications": identifications,
            "confidence": confidence,
            "verification_status": verification_status,
            "source": source,
            "evidence": evidence,
            "recorded_at": recorded_at,
            "oem_part_numbers": oem_part_numbers,
            "manufacturer_ids": manufacturer_ids,
            "vehicle_ids": vehicle_ids,
        }
        records[asset_id] = record
        by_confidence[confidence] += 1
        for maker_id in manufacturer_ids:
            by_manufacturer[maker_id] += 1
        if oem_part_numbers:
            with_part_number += 1
        if manufacturer_ids:
            with_manufacturer += 1
        if vehicle_ids:
            with_vehicle_application += 1
        compact[asset_id] = {
            "confidence": confidence,
            "verification_status": verification_status,
            "oem_part_numbers": [p["part_number"] for p in oem_part_numbers],
            "manufacturer_ids": manufacturer_ids,
            "vehicle_ids": vehicle_ids,
            "evidence": evidence,
            "source": source,
            "recorded_at": recorded_at,
        }

    counts = {
        "assets": len(records),
        "by_confidence": {level: by_confidence.get(level, 0) for level in CONFIDENCE_LEVELS},
        "with_oem_part_number": with_part_number,
        "with_manufacturer": with_manufacturer,
        "with_vehicle_application": with_vehicle_application,
        "by_manufacturer": dict(sorted(by_manufacturer.items())),
        "cross_reference_entries_accepted": len(accepted),
    }
    doc = {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "note": "The OEM identification record of every stored asset. An OEM part number is recorded only from an accepted "
                "cross-reference entry with an evidence URL and date; no part number is invented or inferred from geometry, "
                "a part name or visual similarity. A field with no evidence stays null. recorded_at is the asset's own "
                "metadata date_added, never a build timestamp.",
        "confidence_levels": CONFIDENCE_LEVELS,
        "rules": RULES,
        "fields": FIELDS,
        "identification_fields": IDENTIFICATION_FIELDS,
        "counts": counts,
        "assets": records,
    }
    write_json(IDENTIFICATIONS_PATH, doc)
    write_json(INDEX_PATH, {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "note": "Compact OEM identification per asset, read by the viewer's Technical panel. The full record is "
                "data/oem/identifications.json.",
        "confidence_levels": CONFIDENCE_LEVELS,
        "counts": counts,
        "assets": compact,
    })
    return doc


def write_report(doc: dict[str, Any]) -> None:
    counts = doc["counts"]
    lines = [
        "# OEM identification report (Phase 5.2)",
        "",
        "Generated by `07_TOOLS_AND_CONVERSION/Intelligence/build_oem_identification.py` from",
        "`ASSET_INDEX.json`, every asset's `metadata.json`, the OEM cross-reference drop and",
        "`data/compatibility/oem_cross_reference.json`.",
        "",
        "## What was found",
        "",
    ]
    lines += md_table(["Measure", "Count"], [
        ["Assets with an identification record", counts["assets"]],
        ["Accepted OEM cross-reference entries", counts["cross_reference_entries_accepted"]],
        ["Assets with an OEM part number", counts["with_oem_part_number"]],
        ["Assets with a manufacturer identity", counts["with_manufacturer"]],
        ["Assets with a vehicle application", counts["with_vehicle_application"]],
    ])
    lines += ["", "By confidence level:", ""]
    lines += md_table(["Confidence", "Assets", "Meaning"],
                      [[level, counts["by_confidence"].get(level, 0), meaning]
                       for level, meaning in doc["confidence_levels"].items()])
    lines += [
        "",
        "## Fields of an identification",
        "",
    ]
    lines += md_table(["Field", "Rule"], [
        ["oem_part_number", "Recorded only from an accepted cross-reference entry (D1); null otherwise."],
        ["manufacturer_id", "From an accepted entry, or from a brand field that resolves to a curated manufacturer (D3)."],
        ["brand", "The metadata brand field when it names a brand; null when it is 'Unbranded' (D4)."],
        ["vehicle_model / model_year / engine_variant / transmission_variant", "Recorded only when a source states them; null otherwise."],
        ["component_category", "The asset's own component category."],
        ["interchange_references / supplier_reference", "Recorded only from an accepted entry; empty until one names them."],
        ["applicable_vehicles", "The entry's vehicle ids, model year, engine code and fitment statement; empty lists/null otherwise."],
    ])
    lines += [
        "",
        "## The rules applied",
        "",
    ]
    lines += [f"- {rule}" for rule in doc["rules"]]
    lines += [
        "",
        "## Why every part number is still null",
        "",
        "No public OEM parts catalogue was searched or licensed in this project: the cross-reference drop",
        "(`07_TOOLS_AND_CONVERSION/Intelligence/oem_cross_reference.json`) has no entry, so no asset has an",
        "OEM part number. The brand fields recorded in metadata.json are 'Unbranded' (or absent), which the",
        "source itself uses to say that no brand is named; a manufacturer identity is therefore also null.",
        "The record is UNKNOWN for every asset, which is the honest value, not a failure.",
        "",
    ]
    write_text(REPORTS / "OEM_IDENTIFICATION_REPORT.md", "\n".join(lines))


def main() -> int:
    doc = build()
    write_report(doc)
    counts = doc["counts"]
    print(f"oem identification: {counts['assets']} assets, "
          + ", ".join(f"{k} {v}" for k, v in counts["by_confidence"].items())
          + f", with part number {counts['with_oem_part_number']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
