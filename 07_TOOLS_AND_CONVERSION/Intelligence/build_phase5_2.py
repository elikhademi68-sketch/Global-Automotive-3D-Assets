#!/usr/bin/env python3
"""Build every Phase 5.2 data document and report, in dependency order.

Order (each step is idempotent, so running this twice writes identical bytes):
  1. systems, exploded hierarchies and the entity graph
  2. OEM identification records
  3. the compatibility engine (it reads the OEM identifications)
  4. mechanical validation of every exploded assembly
  5. the entity graph again, so its OEM and compatibility edges are present
  6. the Release-asset inventory and its verification state file
  7. the unified data quality audit
  8. data/phase5_2/index.json: the counts of every step, for the reports

Writes nothing outside data/, reports/phase5_2/ and data/acquisition/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "data"
REPORTS = ROOT / "reports" / "phase5_2"
for _path in (str(HERE), str(ROOT / "07_TOOLS_AND_CONVERSION" / "Validation"),
              str(ROOT / "07_TOOLS_AND_CONVERSION" / "Acquisition")):
    if _path not in sys.path:
        sys.path.insert(0, _path)
import build_compatibility_engine as engine_mod  # noqa: E402
import build_mechanical_validation as mech_mod  # noqa: E402
import build_oem_identification as oem_mod  # noqa: E402
import build_phase5_2_graph as graph_mod  # noqa: E402
import fetch_release_assets as release_mod  # noqa: E402
import audit_phase5_2 as audit_mod  # noqa: E402


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    statuses: dict[str, int] = {}
    statuses["graph_first_pass"] = graph_mod.main()
    oem_doc = oem_mod.build()
    oem_mod.write_report(oem_doc)
    engine_doc = engine_mod.build()
    engine_mod.write_report(engine_doc)
    validation_doc = mech_mod.validate_all()
    mech_mod.write_report(validation_doc)
    statuses["graph_final_pass"] = graph_mod.main()
    statuses["release_inventory"] = release_mod.main(["--mode", "inventory"])
    audit_doc = audit_mod.audit()
    audit_mod.write_report(audit_doc)

    index = load_json(ROOT / "ASSET_INDEX.json") or {}
    assets = index.get("assets") or []
    summary = index.get("summary") or {}
    exploded_index = load_json(DATA / "exploded" / "index.json") or {}
    coverage = load_json(DATA / "exploded" / "coverage.json") or {}
    systems_doc = load_json(DATA / "systems" / "index.json") or {}
    hierarchies = load_json(DATA / "exploded" / "hierarchies.json") or {}
    graph_index = load_json(DATA / "graph" / "index.json") or {}
    inventory_doc = load_json(DATA / "acquisition" / "release_inventory.json") or {}
    downloads_doc = load_json(DATA / "acquisition" / "release_downloads.json") or {}
    compat_index = load_json(DATA / "compatibility" / "index.json") or {}
    counts = {
        "assets": summary.get("total_assets", len(assets)),
        "complete_vehicles": (summary.get("by_asset_type") or {}).get("complete_vehicle", 0),
        "components": (summary.get("by_asset_type") or {}).get("component", 0),
        "exploded_assemblies": len(exploded_index.get("assets") or []),
        "exploded_coverage": coverage.get("counts") or {},
        "systems": (systems_doc.get("counts") or {}),
        "hierarchies": (hierarchies.get("counts") or {}),
        "graph": {"entities": (graph_index.get("counts") or {}).get("entities", 0),
                  "edges": (graph_index.get("counts") or {}).get("edges", 0)},
        "mechanical": validation_doc.get("counts") or {},
        "oem": oem_doc.get("counts") or {},
        "compatibility": {"components": (engine_doc.get("counts") or {}).get("components") or {},
                          "vehicles": (engine_doc.get("counts") or {}).get("vehicles") or {},
                          "index_counts": compat_index.get("counts") or {}},
        "release": {"inventory": inventory_doc.get("counts") or {},
                    "downloads": downloads_doc.get("counts") or {}},
        "quality": audit_doc.get("counts") or {},
        "step_exit_codes": statuses,
    }
    write_json(DATA / "phase5_2" / "index.json", {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Intelligence/build_phase5_2.py",
        "note": "The counts of every Phase 5.2 builder step, read back from the documents those steps wrote. The master "
                "report quotes these numbers; none is typed in by hand.",
        "counts": counts,
        "documents": [
            "data/systems/index.json",
            "data/exploded/hierarchies.json",
            "data/graph/index.json",
            "data/graph/edges.json",
            "data/oem/identifications.json",
            "data/oem/index.json",
            "data/compatibility/engine.json",
            "data/mechanical/validation.json",
            "data/acquisition/release_inventory.json",
            "data/acquisition/release_downloads.json",
            "data/quality/audit_phase5_2.json",
        ],
        "reports": [
            "reports/phase5_2/ASSEMBLY_EXPANSION_REPORT.md",
            "reports/phase5_2/ASSEMBLY_COVERAGE.md",
            "reports/phase5_2/MECHANICAL_VALIDATION_REPORT.md",
            "reports/phase5_2/OEM_IDENTIFICATION_REPORT.md",
            "reports/phase5_2/COMPATIBILITY_INTELLIGENCE_REPORT.md",
            "reports/phase5_2/ACQUISITION_REPORT.md",
            "reports/phase5_2/REMAINING_DOWNLOADS.md",
            "reports/phase5_2/DATA_QUALITY_AUDIT.md",
        ],
    })
    print("phase5.2: " + ", ".join(f"{k} {v}" for k, v in
                                  [("systems", (systems_doc.get("counts") or {}).get("systems")),
                                   ("assets assigned", (systems_doc.get("counts") or {}).get("assigned")),
                                   ("hierarchies", (hierarchies.get("counts") or {}).get("assemblies")),
                                   ("graph edges", (graph_index.get("counts") or {}).get("edges")),
                                   ("mechanical assemblies", (validation_doc.get("counts") or {}).get("assemblies_validated")),
                                   ("oem assets", (oem_doc.get("counts") or {}).get("assets")),
                                   ("release assets", (inventory_doc.get("counts") or {}).get("release_assets")),
                                   ("audit findings", (audit_doc.get("counts") or {}).get("findings"))]
                                  if v is not None))
    return 0 if all(code == 0 for code in statuses.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
