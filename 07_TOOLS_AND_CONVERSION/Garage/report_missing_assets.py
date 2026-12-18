#!/usr/bin/env python3
"""Phase 6.1: the garage missing-assets report.

Reads the slot list in ``garage_real_sources.json``, the generated placeholder
library (``data/garage/equipment.json``), the acquired real assets
(``data/garage/acquired/equipment.json`` and ``materials.json``) and the last
acquisition decisions, and states for every slot:

  * how many generated class-D placeholders stand in for it,
  * how many real acquired assets cover it,
  * whether the slot has any real asset at all,
  * what is still missing, and why (no source offers it, or a candidate was
    rejected).

It never counts a candidate as an asset and never calls a placeholder real.

Writes data/garage/missing_assets.json and reports/phase6_1/MISSING_ASSETS.md.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCES = HERE / "garage_real_sources.json"
GARAGE_DATA = ROOT / "data" / "garage"
OUT_PATH = GARAGE_DATA / "missing_assets.json"
REPORT_PATH = ROOT / "reports" / "phase6_1" / "MISSING_ASSETS.md"
GENERATED_BY = "07_TOOLS_AND_CONVERSION/Garage/report_missing_assets.py"

# What a real two-post lift, tyre changer, wheel balancer, OBD scanner and rolling
# road would need, and which slots this repository models only as placeholders.
PLACEHOLDER_ONLY_NOTE = (
    "Only the generated class-D placeholder covers this slot. Poly Haven publishes no model of this "
    "equipment; a real asset needs a source that offers it under a redistribution-permitting licence."
)


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def main() -> int:
    rules = load_json(SOURCES) or {}
    placeholders = (load_json(GARAGE_DATA / "equipment.json") or {}).get("equipment") or []
    acquired = (load_json(GARAGE_DATA / "acquired" / "equipment.json") or {}).get("equipment") or []
    materials = (load_json(GARAGE_DATA / "acquired" / "materials.json") or {}).get("materials") or []
    decisions = (load_json(GARAGE_DATA / "acquired" / "decisions.json") or {}).get("decisions") or []
    slot_to_placeholders = (load_json(GARAGE_DATA / "acquired" / "equipment.json") or {}) \
        .get("slot_to_placeholders") or {}

    rejected_by_slot: dict[str, list[str]] = {}
    for row in decisions:
        if row.get("decision") == "rejected":
            rejected_by_slot.setdefault(str(row.get("slot")), []).append(
                f"{row.get('candidate_id')}: {row.get('reason')}")
    # A real reason (a licence, a download, a duplicate, a size cap) is more useful
    # than the per-slot cap noise, so it is listed first.
    for slot, reasons in rejected_by_slot.items():
        reasons.sort(key=lambda text: ("per-slot cap" in text, text))

    material_slots = {str(row.get("slot")) for row in materials}
    slots: list[dict[str, Any]] = []
    for rule in rules.get("model_slots") or []:
        slot = str(rule["slot"])
        real = [row for row in acquired if row.get("slot") == slot]
        names = slot_to_placeholders.get(slot) or []
        placeholder_ids = [row["equipment_id"] for row in placeholders
                           if row["equipment_id"] in names]
        has_real = bool(real)
        slots.append({
            "slot": slot,
            "name": rule.get("name"),
            "purpose": rule.get("purpose"),
            "placeholders": placeholder_ids,
            "placeholder_count": len(placeholder_ids),
            "real_asset_count": len(real),
            "real_assets": [row["asset_id"] for row in real],
            "status": "real_asset_acquired" if has_real else "placeholder_only",
            "note": ("Real CC0 assets are stored for this slot." if has_real
                     else PLACEHOLDER_ONLY_NOTE),
            "rejected_candidates": rejected_by_slot.get(slot, [])[:8],
        })
    texture_slots = []
    for rule in rules.get("texture_slots") or []:
        slot = str(rule["slot"])
        real = [row for row in materials if row.get("slot") == slot]
        texture_slots.append({
            "slot": slot,
            "name": rule.get("name"),
            "purpose": rule.get("purpose"),
            "real_material_count": len(real),
            "real_materials": [row["asset_id"] for row in real],
            "status": "real_material_acquired" if real else "generated_colour_only",
            "note": ("Real CC0 PBR material maps are stored for this slot." if real
                     else "Only the per-configuration flat colour is applied: no real texture "
                          "set is stored."),
        })

    document = {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "note": "What the garage still lacks: a slot is 'placeholder_only' when only its generated "
                "class-D stand-in exists. A rejected candidate is not an asset.",
        "real_equipment_assets": len(acquired),
        "real_material_sets": len(materials),
        "placeholder_assets": len(placeholders),
        "slots_with_real_assets": sum(1 for row in slots if row["status"] == "real_asset_acquired"),
        "slots_placeholder_only": sum(1 for row in slots if row["status"] == "placeholder_only"),
        "slots": slots,
        "texture_slots": texture_slots,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = ["# Garage missing-assets report (Phase 6.1)", "",
             f"Generated by `{GENERATED_BY}`.", "",
             f"- Real equipment assets stored: **{len(acquired)}**",
             f"- Real PBR material sets stored: **{len(materials)}**",
             f"- Generated placeholders: **{len(placeholders)}**",
             f"- Equipment slots with a real asset: **{document['slots_with_real_assets']}** of "
             f"**{len(slots)}**",
             f"- Equipment slots on a placeholder only: **{document['slots_placeholder_only']}**", "",
             "## Equipment slots", "",
             "| Slot | Placeholders | Real assets | Status |", "| --- | ---: | ---: | --- |"]
    for row in slots:
        lines.append(f"| {row['name']} (`{row['slot']}`) | {row['placeholder_count']} | "
                     f"{row['real_asset_count']} | {row['status']} |")
    lines += ["", "## Environment material slots", "",
               "| Slot | Real material sets | Status |", "| --- | ---: | --- |"]
    for row in texture_slots:
        lines.append(f"| {row['name']} (`{row['slot']}`) | {row['real_material_count']} | "
                     f"{row['status']} |")
    missing = [row for row in slots if row["status"] == "placeholder_only"]
    if missing:
        lines += ["", "## Still missing real equipment", ""]
        for row in missing:
            lines.append(f"- **{row['name']}** (`{row['slot']}`): {row['note']}")
            for reason in row["rejected_candidates"]:
                lines.append(f"  - rejected: {reason}")
    lines += ["", "## Reading this report", "",
              "- A placeholder is a generated class-D model built in this repository; it is not a "
              "real asset and it is never counted as one here.",
              "- A rejected candidate is recorded with its reason and is not stored.",
              "- No fitment to any vehicle is claimed for any equipment item.", ""]
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"garage missing assets: {len(acquired)} real equipment, {len(materials)} material sets, "
          f"{document['slots_placeholder_only']} of {len(slots)} slots placeholder-only")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
