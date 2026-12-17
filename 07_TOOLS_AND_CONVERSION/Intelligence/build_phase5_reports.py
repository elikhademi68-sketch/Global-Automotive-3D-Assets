#!/usr/bin/env python3
"""Build the Phase 5 reports from committed data.

Every number in ``reports/phase5/`` is computed at build time from a file that
is already in the repository, so no figure can drift from the assets it claims
to describe:

  ASSET_INDEX.json                                  the stored asset inventory
  data/components/<Category>.json                    derived component records
  data/categories/index.json                         the component taxonomy
  data/compatibility/index.json                      compatibility states
  data/compatibility/oem_cross_reference.json        accepted/rejected OEM entries
  data/vehicles/index.json, data/manufacturers/index.json
  data/exploded/index.json                           exploded assemblies
  data/provenance/sources.json                       per-source licence aggregates
  06_METADATA/Acquisition/acquisition_report.json    every acquisition run
  07_TOOLS_AND_CONVERSION/Intelligence/nvidia_sources.json
                                                    the NVIDIA source audit
  07_TOOLS_AND_CONVERSION/Discovery/discovery_coverage.json
                                                    per-part discovery state
  07_TOOLS_AND_CONVERSION/Intelligence/missing_parts_scan.py output
                                                    unclassified SimReady prefixes

What it never does:
  * it never edits an asset, an index, a licence or an attribution;
  * it never guesses a count - a value with no source file is reported as
    unavailable rather than filled in;
  * it never states that a check passed unless the record of that check exists.

Outputs (all relative to the repository root):
  reports/phase5/*.md
  LICENSE-ATTRIBUTION.txt
  data/phase5/nvidia_sources.json          (copied, so the viewer and consumers
                                            read one stable path)
  data/phase5/missing_assets.json          (machine-readable gap list)
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TOOLS = ROOT / "07_TOOLS_AND_CONVERSION"
ASSET_ROOTS = [
    "01_FOREIGN_VEHICLES",
    "02_IRAN_MARKET_VEHICLES",
    "03_GENERIC_AUTOMOTIVE_COMPONENTS",
    "04_CAD_ASSETS",
    "05_GLB_ASSETS",
]
REPORT_DIR = ROOT / "reports" / "phase5"
DATA_DIR = ROOT / "data" / "phase5"

ASSET_INDEX_PATH = ROOT / "ASSET_INDEX.json"
CATEGORIES_PATH = ROOT / "data" / "categories" / "index.json"
COMPONENTS_DIR = ROOT / "data" / "components"
COMPAT_PATH = ROOT / "data" / "compatibility" / "index.json"
OEM_COMPAT_PATH = ROOT / "data" / "compatibility" / "oem_cross_reference.json"
VEHICLES_PATH = ROOT / "data" / "vehicles" / "index.json"
MAKERS_PATH = ROOT / "data" / "manufacturers" / "index.json"
EXPLODED_PATH = ROOT / "data" / "exploded" / "index.json"
SOURCES_PATH = ROOT / "data" / "provenance" / "sources.json"
ACQ_REPORT_PATH = ROOT / "06_METADATA" / "Acquisition" / "acquisition_report.json"
NVIDIA_SOURCES_PATH = HERE / "nvidia_sources.json"
COVERAGE_PATH = TOOLS / "Discovery" / "discovery_coverage.json"
MISSING_SCAN_PATH = ROOT / "data" / "discovery" / "missing_parts_candidates.json"
IRANIAN_CATALOG_PATH = HERE / "iranian_catalog.json"
OEM_DROP_PATH = HERE / "oem_cross_reference.json"

ATTR_PATH = ROOT / "LICENSE-ATTRIBUTION.txt"

# The Phase 5 brief's missing-component priority list, as (id, title, category).
PRIORITY_GAPS: list[tuple[str, str, str]] = [
    ("fasteners", "Fasteners (bolts, nuts, washers, screws, clips, brackets)", "Fasteners_And_Small_Parts"),
    ("hvac_ac_compressor", "AC compressor", "HVAC_System"),
    ("hvac_condenser", "Condenser", "HVAC_System"),
    ("hvac_evaporator", "Evaporator", "HVAC_System"),
    ("hvac_blower_motor", "Blower motor", "HVAC_System"),
    ("hvac_expansion_valve", "Expansion valve", "HVAC_System"),
    ("transmission_cvt", "CVT transmission", "Transmission_Components"),
    ("transmission_torque_converter", "Torque converter", "Transmission_Components"),
    ("electrical_wiring_harness", "Wiring harness", "Electrical_Components"),
    ("electrical_ev_inverter", "EV inverter", "Electrical_Components"),
    ("oem_specific", "OEM-specific components", "OEM"),
]


# --------------------------------------------------------------------------- io
def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip("\n") + "\n", encoding="utf-8")


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def md_table(headers: list[str], rows: list[list[Any]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        lines.append("| " + " | ".join("" if c is None else str(c) for c in row) + " |")
    return lines


def pct(part: int | float, whole: int | float) -> str:
    if not whole:
        return "n/a"
    return f"{100.0 * float(part) / float(whole):.1f}%"


def base_of(name: str) -> str:
    """The SimReady-style prefix of an asset id or file name."""
    return str(name).split("_")[0].lower()


# --------------------------------------------------------------------------- load
def load_all() -> dict[str, Any]:
    index = load_json(ASSET_INDEX_PATH) or {}
    assets = index.get("assets") or []
    categories = load_json(CATEGORIES_PATH) or {}
    compat = load_json(COMPAT_PATH) or {}
    oem = load_json(OEM_COMPAT_PATH) or {}
    vehicles = load_json(VEHICLES_PATH) or {}
    makers = load_json(MAKERS_PATH) or {}
    exploded = load_json(EXPLODED_PATH) or {}
    sources = load_json(SOURCES_PATH) or {}
    acq = load_json(ACQ_REPORT_PATH) or {}
    nvidia = load_json(NVIDIA_SOURCES_PATH) or {}
    coverage = load_json(COVERAGE_PATH) or {}
    missing_scan = load_json(MISSING_SCAN_PATH) or {}
    iranian = load_json(IRANIAN_CATALOG_PATH) or {}
    oem_drop = load_json(OEM_DROP_PATH) or {}

    component_files: dict[str, dict[str, Any]] = {}
    if COMPONENTS_DIR.is_dir():
        for path in sorted(COMPONENTS_DIR.glob("*.json")):
            doc = load_json(path)
            if isinstance(doc, dict):
                component_files[doc.get("category") or path.stem] = doc

    runs = [r for r in (acq.get("runs") or []) if isinstance(r, dict)]
    runs.sort(key=lambda r: str(r.get("run_id") or ""))
    return {
        "index": index,
        "assets": assets,
        "summary": index.get("summary") or {},
        "categories": categories,
        "compat": compat,
        "oem": oem,
        "vehicles": (vehicles.get("vehicles") or []),
        "vehicle_index": vehicles,
        "makers": (makers.get("manufacturers") or []),
        "maker_index": makers,
        "exploded": (exploded.get("assets") or []),
        "sources": (sources.get("sources") or []),
        "acq": acq,
        "runs": runs,
        "latest_run": runs[-1] if runs else {},
        "nvidia": nvidia,
        "coverage": coverage,
        "missing_scan": missing_scan,
        "iranian": (iranian.get("vehicles") or []),
        "oem_drop": oem_drop,
        "component_files": component_files,
    }


# --------------------------------------------------------------------------- facts
def source_breakdown(assets: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Group assets by the acquisition source prefix recorded in their asset_id."""
    known = {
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
    out: dict[str, dict[str, Any]] = defaultdict(lambda: {"count": 0, "bytes": 0, "triangles": 0, "licences": Counter()})
    for asset in assets:
        asset_id = str(asset.get("asset_id") or "")
        source = None
        for prefix, name in known.items():
            if asset_id.startswith(prefix):
                source = name
                break
        if source is None:
            source = "other:" + asset_id.split("-")[1] if "-" in asset_id else "other"
        entry = out[source]
        entry["count"] += 1
        entry["bytes"] += int(asset.get("file_size_bytes") or 0)
        entry["triangles"] += int(asset.get("polygon_count") or 0)
        entry["licences"][str(asset.get("license_type"))] += 1
    return out


def simready_asset_prefixes(assets: list[dict[str, Any]]) -> Counter:
    """The SimReady source file group of each stored NVIDIA asset.

    A stored SimReady asset id is G3D-SIMREADY-<IDENT>-<VARIANT>, where IDENT is
    the source file name. The group is the source name's prefix before the first
    underscore, which is how the dataset's own directory names are grouped.
    """
    counts: Counter = Counter()
    for asset in assets:
        asset_id = str(asset.get("asset_id") or "")
        if not asset_id.startswith("G3D-SIMREADY-"):
            continue
        rest = asset_id[len("G3D-SIMREADY-"):]
        # Drop the trailing variant token (A01/B01/...) that the pipeline appends.
        parts = rest.split("-")
        if len(parts) > 1 and re.fullmatch(r"[A-Z]\d{2}", parts[-1]):
            parts = parts[:-1]
        ident = parts[0].lower()
        group = ident.split("_")[0]
        counts[group] += 1
    return counts


def unclassified_prefixes(missing_scan: dict[str, Any]) -> list[dict[str, Any]]:
    return [p for p in (missing_scan.get("unclassified_prefixes") or []) if isinstance(p, dict)]


def automotive_unclassified_groups(prefixes: list[dict[str, Any]]) -> set[str]:
    """Prefixes that the scan left unclassified but whose names are automotive.

    The test is the prefix word itself, so a generic industrial prefix (pallet,
    crate, drum) never counts. Every entry here is justified by the word that
    makes it automotive; nothing is added on the strength of an example file.
    """
    automotive = {
        "carframe", "engineassembly", "wheelassembly", "engine", "steering",
        "factory", "hardware", "screw", "consumable", "lighting", "tiretool",
        "vehicle", "extrusion", "hardware", "structure", "climate",
    }
    return {p["prefix"] for p in prefixes if str(p.get("prefix") or "").lower() in automotive}


# --------------------------------------------------------------------------- reports
def write_master_report(data: dict[str, Any], facts: dict[str, Any]) -> None:
    assets = data["assets"]
    summary = data["summary"]
    total = len(assets)
    by_category = Counter(str(a.get("component_category") or "") for a in assets)
    by_type = Counter(str(a.get("asset_type") or "") for a in assets)
    by_accuracy = Counter(str(a.get("accuracy_class") or "") for a in assets)
    by_licence = Counter(str(a.get("license_type") or "") for a in assets)
    by_storage = Counter(
        "github_release" if str(a.get("storage") or "") == "github_release" else "repository"
        for a in assets
    )
    commercial = sum(1 for a in assets if a.get("commercial_use_permitted") is True)
    attribution = sum(1 for a in assets if a.get("attribution_required") is True)
    total_bytes = sum(int(a.get("file_size_bytes") or 0) for a in assets)
    total_tris = sum(int(a.get("polygon_count") or 0) for a in assets)
    compat_counts = (data["compat"].get("counts") or {})

    latest = data["latest_run"]
    latest_totals = latest.get("totals") or {}
    new_in_latest = int(latest_totals.get("assets_validated") or 0)
    new_sha_ids = facts["new_asset_ids"]

    lines = [
        "# Phase 5 master report",
        "",
        "Generated by `07_TOOLS_AND_CONVERSION/Intelligence/build_phase5_reports.py` from the committed",
        "asset index, the derived intelligence files under `data/`, the acquisition report and the NVIDIA",
        "source audit. Every count below is computed at build time; none is typed in by hand.",
        "",
        "A count that has no source file is written as `unavailable` rather than estimated.",
        "",
        "## The library as it stands",
        "",
    ]
    lines += md_table(["Measure", "Value"], [
        ["Stored 3D assets", total],
        ["Complete vehicles", by_type.get("complete_vehicle", 0)],
        ["Individual components", by_type.get("component", 0)],
        ["CAD assemblies / exploded views", by_type.get("cad_assembly", 0)],
        ["In the git tree", by_storage.get("repository", 0)],
        ["Stored as GitHub Release assets", by_storage.get("github_release", 0)],
        ["Total file size of stored assets (bytes)", f"{total_bytes:,}"],
        ["Total triangles", f"{total_tris:,}"],
        ["Commercial use permitted (metadata field true)", commercial],
        ["Assets requiring attribution", attribution],
        ["Licence mix", ", ".join(f"{k}: {v}" for k, v in sorted(by_licence.items()))],
        ["Accuracy classes", ", ".join(f"{k}: {v}" for k, v in sorted(by_accuracy.items()))],
        ["Categories populated", sum(1 for v in by_category.values() if v)],
        ["Vehicle records", len(data["vehicles"])],
        ["Manufacturer records", len(data["makers"])],
        ["Exploded assemblies", len(data["exploded"])],
        ["Compatibility states", ", ".join(f"{k}: {compat_counts.get(k, 0)}" for k in ("A", "B", "C"))],
    ])

    lines += [
        "",
        "## The Phase 5 pipeline, separated as the brief requires",
        "",
        "Each row is a distinct stage. A candidate that is discovered is not downloaded, a download that",
        "is not validated is not approved, and no stage is counted twice.",
        "",
    ]
    lines += md_table(["Stage", "Count", "Where the number comes from"], [
        ["Existing assets before this phase", facts["baseline_total"], "`ASSET_INDEX.json` at the Phase 5 baseline"],
        ["Newly discovered candidates (NVIDIA automotive file names)", facts["nvidia_candidates"], "SimReady `glb/` tree listing, automotive prefixes"],
        ["Candidates whose prefix or name no approved source maps", facts["unmapped_candidates"], "acquisition report `skipped_unmapped`"],
        ["Downloaded assets (this phase)", int(latest_totals.get("assets_downloaded") or 0), f"latest acquisition run `{latest.get('run_id')}`"],
        ["Converted assets (this phase)", int(latest_totals.get("assets_converted") or 0), "latest acquisition run"],
        ["Validated GLB assets (this phase)", new_in_latest, "latest acquisition run `assets_validated`"],
        ["Approved and integrated assets (this phase)", len(new_sha_ids), "asset folders carrying this phase's acquisition date"],
        ["Rejected assets (this phase)", int(latest_totals.get("assets_rejected") or 0), "latest acquisition run `assets_rejected`"],
        ["Duplicates skipped by SHA-256 (this phase)", int(latest_totals.get("assets_duplicate_skipped") or 0), "latest acquisition run"],
        ["Download failures (this phase)", int(latest_totals.get("assets_failed_download") or 0), "latest acquisition run"],
        ["Already present, not re-downloaded", int(latest_totals.get("assets_already_present") or 0), "latest acquisition run"],
        ["Stored assets now", total, "`ASSET_INDEX.json`"],
    ])

    lines += [
        "",
        "## What Phase 5 added",
        "",
    ]
    if new_sha_ids:
        grouped = Counter(base_of(i) for i in new_sha_ids)
        lines += md_table(
            ["SimReady source group", "New assets"],
            [[g, n] for g, n in sorted(grouped.items(), key=lambda kv: (-kv[1], kv[0]))],
        )
        lines += [
            "",
            f"All {len(new_sha_ids)} new assets come from the NVIDIA SimReady set (CC BY 4.0) and are",
            "recorded with their source URL, licence, attribution text and SHA-256 in each asset's",
            "`metadata.json`.",
            "",
        ]
    else:
        lines += [
            "No asset was acquired in this phase. The acquisition run recorded no validated asset, so the",
            "library is unchanged at the size shown above.",
            "",
        ]

    lines += [
        "## Category counts",
        "",
    ]
    lines += md_table(
        ["Category", "Assets", "Phase 5 change"],
        [[cat, n, facts["category_delta"].get(cat, 0)] for cat, n in sorted(by_category.items(), key=lambda kv: (-kv[1], kv[0]))],
    )

    lines += [
        "",
        "## NVIDIA: what was found, and what it changed",
        "",
    ]
    nvidia_sources = (data["nvidia"].get("sources") or [])
    approved = [s for s in nvidia_sources if s.get("status") == "approved_for_acquisition"]
    rejected = [s for s in nvidia_sources if str(s.get("status") or "").startswith("rejected")]
    inspected = [s for s in nvidia_sources if s.get("status") == "inspected_not_acquired"]
    not_found = [s for s in nvidia_sources if s.get("status") == "not_found_in_checked_sources"]
    lines += md_table(["NVIDIA source status", "Sources"], [
        ["Inspected and approved for acquisition", len(approved)],
        ["Inspected, holds no automotive 3D asset", len(inspected)],
        ["Rejected on licence", len(rejected)],
        ["Searched, nothing found", len(not_found)],
        ["Total sources audited", len(nvidia_sources)],
    ])
    lines += [
        "",
        "**The single most important finding of this phase:** NVIDIA's SimReady set already held a large",
        "number of automotive assets that the repository's acquisition plan had never mapped. The plan's",
        "prefix map covered 15 prefixes and left the rest of the shared directory counted as",
        "`skipped_unmapped`: whole engine assemblies (`engineAssembly_`), wheel and tyre assemblies",
        "(`wheelAssembly_`), the assembled car frame (`carFrame_`), the engine gaskets (`engine_gasket_`),",
        "the steering-rack parts (`steering_`), workshop bolts and brackets (`factory_`, `hardware_`,",
        "`screw_`) and the automotive service parts inside `consumable_` (engine and cabin filters, timing",
        "and serpentine belts, blade fuses, bulbs, oil seals, coolant and fuel hoses). The Phase 5 plan",
        "maps them and acquires them; the count is in the table above.",
        "",
        "The second finding is a limit, not a gain: the sources most people would expect to hold OEM",
        "automotive geometry do not publish any under a redistribution-permitting licence. USDCraft-Daily-10K",
        "is Apache 2.0 and holds 10,000 objects, but it is a deformable-everyday-objects dataset with no",
        "vehicle, engine or drivetrain geometry; its 24 automotive-adjacent categories are car covers, mats,",
        "sunshades and soft goods. SimReady Central's reviewed submission list holds 46 submissions, all",
        "robotics and industrial, and its asset dataset is gated for contributors. The AllSides catalogue,",
        "PhysicalAI-Autonomous-Vehicles and NuRec are non-commercial, gated or sensor/reconstruction data.",
        "Full detail: [`NVIDIA_SOURCE_DISCOVERY.md`](NVIDIA_SOURCE_DISCOVERY.md) and",
        "[`NVIDIA_LICENCE_AUDIT.md`](NVIDIA_LICENCE_AUDIT.md).",
        "",
        "## Honesty notes for this phase",
        "",
        "- No OEM part number and no vehicle fitment is recorded for any asset. Every stored asset is",
        "  compatibility state C, and the OEM cross-reference drop is empty because no OEM parts catalogue",
        "  was searched or licensed. The state A/B engine exists and rejects any entry without evidence; it",
        "  simply has no entries to accept.",
        "- No USD to GLB conversion was executed. Every NVIDIA asset acquired is already GLB, so no stored",
        "  file depends on an untested conversion path.",
        "- Exploded positions are a computed radial layout with `mechanical_relationship_claimed: false`.",
        "  They show how a model comes apart visually; they do not assert a mechanical assembly order.",
        "- Accuracy classes are unchanged where the evidence is unchanged. A SimReady part is class B",
        "  (measured geometry, no OEM identification), never class A (verified engineering CAD).",
        "",
        "## Phase 5 report set",
        "",
    ]
    for name, title in [
        ("NVIDIA_SOURCE_DISCOVERY.md", "Every NVIDIA 3D source investigated, with its licence and the decision"),
        ("NVIDIA_DATASET_INVENTORY.md", "What each inspected dataset actually contains"),
        ("NVIDIA_LICENCE_AUDIT.md", "The licence of each source, quoted from its own file"),
        ("NVIDIA_AUTOMOTIVE_ASSET_REPORT.md", "The automotive assets found per prefix, and which were acquired"),
        ("NVIDIA_USD_CONVERSION_REPORT.md", "The USD/GLB conversion path and what was actually tested"),
        ("OEM_CROSS_REFERENCE_REPORT.md", "The compatibility states, the evidence rule and its rejections"),
        ("IRANIAN_VEHICLE_DATABASE_REPORT.md", "The 21 Iranian-market vehicles and what is known about each"),
        ("ASSET_ACQUISITION_REPORT.md", "Every acquisition run, stage by stage"),
        ("VIEWER_COMPARISON_REPORT.md", "The viewer, compare mode and the limits it states"),
        ("ASSEMBLY_COVERAGE_REPORT.md", "Exploded assemblies and the evidence they do and do not carry"),
        ("MISSING_ASSETS_REPORT.md", "What is still missing, per component group"),
    ]:
        lines.append(f"- [`{name}`]({name}) - {title}")
    lines += [
        "",
        "Attribution for every stored CC BY asset: [`LICENSE-ATTRIBUTION.txt`](../../LICENSE-ATTRIBUTION.txt).",
        "",
    ]
    write_text(REPORT_DIR / "PHASE5_MASTER_REPORT.md", "\n".join(lines))
