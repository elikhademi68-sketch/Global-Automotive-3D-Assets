#!/usr/bin/env python3
"""Phase 5.8 production vehicle GLB coverage reports.

Writes, from the repository's own records and nothing else:

  reports/phase5_8/PRODUCTION_VEHICLE_COVERAGE_REPORT.md
  reports/phase5_8/MISSING_GLB_REPORT.md
  reports/phase5_8/ACQUISITION_SOURCE_REPORT.md
  reports/phase5_8/LICENCE_AUDIT.md
  reports/phase5_8/QUALITY_REPORT.md

Every number is read from `07_TOOLS_AND_CONVERSION/Collection/vehicle_catalog.json`,
`data/collection/index.json`, `data/collection/ledger.json`,
`data/collection/mapping.json`, `data/collection/discovery.json` and `ASSET_INDEX.json`.
A value that no record states stays "not recorded"; nothing is predicted or invented.
The viewer verification report is written by hand after the live viewer is checked.
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "data" / "collection"
OUT = ROOT / "reports" / "phase5_8"
CATALOG = HERE / "vehicle_catalog.json"
ASSET_INDEX = ROOT / "ASSET_INDEX.json"

ATTRIBUTION_LICENCES = {"CC-BY-4.0", "CC BY 3.0", "CC BY 2.0", "CC BY 2.0", "CC-BY-SA-4.0",
                        "CC BY-SA 3.0", "CC BY-SA 2.0", "CC BY-SA 4.0", "MIT", "Apache-2.0"}
COMMERCIAL_LICENCES = ATTRIBUTION_LICENCES | {"CC0-1.0", "CC0", "Public domain"}


def load(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def table(headers: list[str], rows: list[list[Any]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(str(c) if c is not None else "" for c in row) + " |")
    return lines


def write(name: str, lines: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text("\n".join(lines) + "\n", encoding="utf-8")


def index_vehicles(index_doc: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(v.get("vehicle_id")): v for v in (index_doc.get("vehicles") or [])
            if isinstance(v, dict) and v.get("vehicle_id")}


def glb_records(ledger: dict[str, Any]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for vehicle_id, record in (ledger.get("vehicles") or {}).items():
        if isinstance(record, dict) and isinstance(record.get("glb"), dict):
            out[str(vehicle_id)] = record["glb"]
    return out


def catalog_rows(catalog: dict[str, Any], mapping: dict[str, Any],
                 index_doc: dict[str, Any], ledger: dict[str, Any]) -> list[dict[str, Any]]:
    by_vehicle = {str(e.get("vehicle_id")): e for e in (mapping.get("catalog_matches") or [])}
    index_by_vehicle = index_vehicles(index_doc)
    glbs = glb_records(ledger)
    rows: list[dict[str, Any]] = []
    for vehicle in catalog.get("vehicles") or []:
        vehicle_id = str(vehicle.get("vehicle_id"))
        match = by_vehicle.get(vehicle_id)
        idx = index_by_vehicle.get(vehicle_id) or {}
        glb = glbs.get(vehicle_id) or (match or {}).get("glb") or {}
        rows.append({
            "vehicle": vehicle,
            "vehicle_id": vehicle_id,
            "brand": vehicle.get("brand"),
            "model": vehicle.get("model"),
            "generation": vehicle.get("generation"),
            "model_years": vehicle.get("model_years"),
            "glb": glb or None,
            "matched": bool(match),
            "match_evidence": (match or {}).get("match") or {},
            "designated_match": bool(match),
            "images": len(idx.get("images") or []),
            "availability": idx.get("availability"),
        })
    return rows


def asset_type_counts() -> dict[str, int]:
    doc = load(ASSET_INDEX)
    counts: Counter[str] = Counter()
    if isinstance(doc, dict):
        for asset in doc.get("assets") or []:
            if isinstance(asset, dict):
                counts[str(asset.get("asset_type") or "unknown")] += 1
    return dict(counts)


def main() -> int:
    catalog = load(CATALOG)
    index_doc = load(DATA / "index.json")
    ledger = load(DATA / "ledger.json")
    mapping = load(DATA / "mapping.json")
    discovery = load(DATA / "discovery.json")
    if not all(isinstance(doc, dict) for doc in (catalog, index_doc, ledger, mapping)):
        print("cannot read the catalog / collection data")
        return 1
    discovery = discovery if isinstance(discovery, dict) else {}

    rows = catalog_rows(catalog, mapping, index_doc, ledger)
    matched = [r for r in rows if r["designated_match"] and r["glb"]]
    missing = [r for r in rows if not (r["designated_match"] and r["glb"])]
    counts = index_doc.get("counts") or {}
    mc = mapping.get("counts") or {}
    sources = ledger.get("sources") or {}
    types = asset_type_counts()

    # 1. Production vehicle coverage report
    lines = [
        "# Production vehicle GLB coverage report (Phase 5.8, generated)",
        "",
        "Generated by `07_TOOLS_AND_CONVERSION/Collection/build_coverage_report.py` from the",
        "curated catalog and the collection records. No number here is predicted.",
        "",
        "## Coverage of the curated catalog",
        "",
    ]
    lines += table(["Measure", "Value"], [
        ["Catalog vehicles (curated)", len(rows)],
        ["Catalog vehicles with a verified production GLB", len(matched)],
        ["Catalog vehicles without a production GLB", len(missing)],
        ["Catalog vehicles with photographs", counts.get("catalog_vehicles_with_photographs", 0)],
        ["Catalog vehicles with both", counts.get("catalog_vehicles_with_both", 0)],
        ["Catalog vehicles with neither", counts.get("catalog_vehicles_without_assets", 0)],
        ["Complete GLBs in the collection", counts.get("glb_models", 0)],
        ["Production vehicle GLBs (catalog matches)", mc.get("production_vehicle_glbs", 0)],
        ["Generic vehicle GLBs (not catalog matches)", mc.get("generic_vehicle_glbs", 0)],
        ["Photographs", counts.get("images", 0)],
        ["Partial vehicle models", counts.get("partial_models", 0)],
    ])
    lines += [
        "",
        "## Asset classes kept separate",
        "",
    ]
    lines += table(["Class", "Count", "Where it is recorded"], [
        ["production_vehicle", mc.get("production_vehicle_glbs", 0),
         "mapping.json entries with catalog_vehicle true; asset_class production_vehicle"],
        ["generic_vehicle", mc.get("generic_vehicle_glbs", 0),
         "mapping.json entries with catalog_vehicle false; asset_class generic_vehicle"],
        ["vehicle_component", types.get("component", 0),
         "ASSET_INDEX.json asset_type component (generic components, not vehicles)"],
        ["incomplete_vehicle", counts.get("partial_models", 0),
         "data/collection/ledger.json partial_models (outside the collection)"],
    ])
    lines += ["", "## Verified production GLB matches", ""]
    if matched:
        lines += table(["Catalog vehicle", "Vehicle id", "GLB", "Triangles", "Licence", "Licence basis"],
                       [[f"{r['brand']} {r['model']} {r['generation']}", r["vehicle_id"],
                         r["glb"].get("file"), r["glb"].get("triangles"), r["glb"].get("licence"),
                         r["glb"].get("licence_basis")]
                        for r in matched])
        lines += ["", "### Match evidence", ""]
        for r in matched:
            match = r["match_evidence"]
            lines += [f"- **{r['brand']} {r['model']} {r['generation']}** (`{r['vehicle_id']}`) — "
                      f"basis {match.get('basis')}, confidence {match.get('confidence')}",
                      "  - " + " | ".join(str(e) for e in (match.get("evidence") or []))]
    else:
        lines += ["No catalog vehicle holds a verified production GLB yet."]
    lines += [
        "",
        "## Limits of the evidence",
        "",
        "- A catalog match needs a distinctive brand token, the model phrase as consecutive",
        "  tokens in the source's own name, path or description, and a specific generation code",
        "  in the source; when the brand and model phrase identify exactly one catalog vehicle",
        "  (one generation in the catalog) and the model is a word, the match is recorded with",
        "  that single-catalog-generation evidence.",
        "- A source name that carries a non-production word (toy, concept, racing, kit, part,",
        "  drift, rally ...) is never a catalog match; it stays a generic vehicle.",
        "- A filename similarity alone never creates a match: a file called `car.glb` or",
        "  `ferrari.glb` without the model phrase stays generic.",
        "- The count above is what the records hold now; the remaining 96 minus matched",
        "  vehicles stay missing until a source with reliable identity evidence is acquired.",
        "",
    ]
    write("PRODUCTION_VEHICLE_COVERAGE_REPORT.md", lines)

    # 2. Missing GLB report by manufacturer and model
    lines = [
        "# Missing production vehicle GLB report (Phase 5.8, generated)",
        "",
        "Generated from `07_TOOLS_AND_CONVERSION/Collection/vehicle_catalog.json` and",
        "`data/collection/mapping.json`. A vehicle is listed here when it is in the catalog",
        "and holds no verified production GLB.",
        "",
        "## By manufacturer",
        "",
    ]
    by_brand: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in missing:
        by_brand[str(r["brand"] or "Unknown")].append(r)
    brand_rows = []
    for brand in sorted(by_brand):
        items = by_brand[brand]
        with_photos = sum(1 for r in items if r["images"] > 0)
        brand_rows.append([brand, len(items), with_photos, len(items) - with_photos])
    lines += table(["Manufacturer", "Missing GLB", "Of which with photographs", "With neither"], brand_rows)
    lines += ["", "## By model", ""]
    lines += table(["Manufacturer", "Model", "Generation", "Model years", "Vehicle id", "Photographs"],
                   [[r["brand"], r["model"], r["generation"], r["model_years"], r["vehicle_id"], r["images"]]
                    for r in sorted(missing, key=lambda r: (str(r["brand"]), str(r["model"])))])
    lines += ["", f"Total missing: **{len(missing)}** of {len(rows)} catalog vehicles.", ""]
    write("MISSING_GLB_REPORT.md", lines)

    # 3. Acquisition source report
    lines = [
        "# Acquisition source report (Phase 5.8, generated)",
        "",
        "Generated from `data/collection/ledger.json` and `data/collection/discovery.json`.",
        "",
        "## Source totals",
        "",
    ]
    source_rows = []
    for name, stats in sorted(sources.items()):
        if not isinstance(stats, dict):
            continue
        tried = sum(int(stats.get(k) or 0) for k in
                    ("search_queries", "search_queries", "considered", "searched", "datasets"))
        acquired = sum(int(stats.get(k) or 0) for k in
                       ("acquired", "downloaded", "copied"))
        source_rows.append([name, tried, acquired, stats.get("bytes", 0),
                             ", ".join(f"{k}={v}" for k, v in sorted(stats.items())
                                       if isinstance(v, int) and v and k not in
                                       {"bytes", "acquired", "downloaded", "copied"})[:220]])
    lines += table(["Source", "Considered / searched", "Acquired", "Bytes", "Rejected / skipped"], source_rows)
    lines += ["", "## Discovery cache", ""]
    gh = discovery.get("github_repositories") or {}
    hf = discovery.get("huggingface_datasets") or {}
    sf = discovery.get("sketchfab_models") or {}
    lines += table(["Cache", "Entries", "With downloads", "Rejected on licence"], [
        ["GitHub repositories", len(gh), sum(int(e.get("downloaded") or 0) for e in gh.values()
                                             if isinstance(e, dict)),
         sum(1 for e in gh.values() if isinstance(e, dict) and e.get("status") == "rejected_licence")],
        ["Hugging Face datasets", len(hf), 0,
         sum(1 for e in hf.values() if isinstance(e, dict) and e.get("status") == "rejected_licence")],
        ["Sketchfab models", len(sf), sum(1 for e in sf.values() if isinstance(e, dict) and e.get("vehicle_id")),
         sum(1 for e in sf.values() if isinstance(e, dict) and e.get("status") == "licence_not_compatible")],
    ])
    lines += ["", "### GitHub repositories searched", ""]
    if gh:
        lines += table(["Repository", "Licence", "Status", "Candidates", "Downloaded", "Checked"],
                       [[name, e.get("licence") or e.get("licence_spdx") or "", e.get("status"),
                         e.get("vehicle_candidates", 0), e.get("downloaded", 0), e.get("checked")]
                        for name, e in sorted(gh.items()) if isinstance(e, dict)])
    else:
        lines += ["No GitHub repository has been recorded."]
    lines += ["", "### Hugging Face datasets searched", ""]
    if hf:
        lines += table(["Dataset", "Licence tag", "Licence", "Status", "Checked"],
                       [[name, e.get("licence_tag"), e.get("licence"), e.get("status"), e.get("checked")]
                        for name, e in sorted(hf.items()) if isinstance(e, dict)])
    else:
        lines += ["No Hugging Face dataset has been recorded."]
    lines += ["", "### Sketchfab models recorded (public search)", ""]
    if sf:
        lines += table(["UID", "Name", "Licence", "Downloadable", "Status", "Catalog vehicle"],
                       [[uid, e.get("name"), e.get("licence"), e.get("downloadable"), e.get("status"),
                         e.get("catalog_vehicle_id") or (e.get("vehicle_id") if e.get("vehicle_id") else "")]
                        for uid, e in list(sf.items())[:120] if isinstance(e, dict)])
    else:
        lines += ["No Sketchfab model has been recorded."]
    lines += ["", "## Collection runs", ""]
    if ledger.get("runs"):
        lines += table(["Run", "Date", "Images", "Repository GLBs", "Release GLBs", "GitHub GLBs",
                        "Hugging Face GLBs", "Sketchfab GLBs", "Bytes"],
                       [[r.get("run_id"), r.get("date"), r.get("images"), r.get("repository_glbs"),
                         r.get("release_glbs"), r.get("github_glbs"), r.get("huggingface_glbs"),
                         r.get("sketchfab_glbs"), r.get("bytes")] for r in ledger["runs"]])
    else:
        lines += ["No run recorded."]
    lines += [
        "",
        "## How the catalog is searched",
        "",
        "- GitHub repository search: one query per catalog vehicle that holds no complete GLB,",
        "  brand + model + generation + `glb` first and brand + model + `glb` second, plus the",
        "  standing repository queries; each repository's tree is read for `.glb`, `.gltf`, `.obj`",
        "  and `.stl` candidates.",
        "- Hugging Face datasets: the catalog brand + model terms, using the declared licence tag.",
        "- Sketchfab: the public search API with the catalog terms, no authentication needed to",
        "  search; a model download still needs `SKETCHFAB_TOKEN` (no token is bypassed).",
        "- Wikimedia Commons, the repository's own complete vehicles and the Mint release assets",
        "  are unchanged from Phase 5.7.",
        "",
    ]
    write("ACQUISITION_SOURCE_REPORT.md", lines)

    # 4. Licence audit
    lines = [
        "# Licence audit (Phase 5.8, generated)",
        "",
        "Generated from `data/collection/ledger.json`, `data/collection/mapping.json` and",
        "`data/collection/index.json`.",
        "",
        "## Production vehicle GLB matches",
        "",
    ]
    audit_rows = []
    for r in matched:
        glb = r["glb"]
        licence = str(glb.get("licence") or "")
        audit_rows.append([f"{r['brand']} {r['model']} {r['generation']}", licence,
                           "yes" if licence in COMMERCIAL_LICENCES else "not recorded",
                           "yes" if licence in ATTRIBUTION_LICENCES or glb.get("attribution_required") else "no",
                           glb.get("licence_basis"), glb.get("source_page") or glb.get("source_url")])
    if audit_rows:
        lines += table(["Catalog vehicle", "Licence", "Commercial use permitted",
                        "Attribution required", "Licence basis", "Source page"], audit_rows)
    else:
        lines += ["No production vehicle GLB is stored yet."]
    lines += ["", "## Licence distribution of every complete GLB in the ledger", ""]
    licence_counts: Counter[str] = Counter()
    for rec in glb_records(ledger).values():
        licence_counts[str(rec.get("licence") or "not recorded")] += 1
    lines += table(["Licence", "Complete GLBs"], [[k, v] for k, v in sorted(licence_counts.items())])
    lines += ["", "## Rejected on licence", ""]
    rejected = []
    for name, e in sorted((discovery.get("github_repositories") or {}).items()):
        if isinstance(e, dict) and e.get("status") == "rejected_licence":
            rejected.append(["GitHub repository", name, e.get("licence_spdx") or "no licence file",
                             "not in the allowed licence set"])
    for name, e in sorted((discovery.get("huggingface_datasets") or {}).items()):
        if isinstance(e, dict) and e.get("status") == "rejected_licence":
            rejected.append(["Hugging Face dataset", name, e.get("licence_tag") or "no licence tag",
                             "not in the allowed licence set"])
    for uid, e in sorted((discovery.get("sketchfab_models") or {}).items()):
        if isinstance(e, dict) and e.get("status") == "licence_not_compatible":
            rejected.append(["Sketchfab model", str(e.get("name") or uid), e.get("licence_label") or "",
                             "licence label not in the allowed set"])
    if rejected:
        lines += table(["Kind", "Source", "Licence", "Reason"], rejected)
    else:
        lines += ["No source is recorded as rejected on licence."]
    lines += [
        "",
        "## Policy",
        "",
        "- Allowed GLB licences: CC0-1.0, CC-BY-4.0, CC BY 3.0, CC BY 2.0, CC-BY-SA-4.0,",
        "  CC BY-SA 3.0, CC BY-SA 2.0, Public domain, MIT and Apache-2.0.",
        "- CC0 and Public domain need no attribution; every other allowed licence does and is",
        "  recorded with `attribution_required: true`.",
        "- Per-file licence: a repository licence is used only when the GitHub API reports it for",
        "  the repository itself; a repository without a licence file is accepted only per file",
        "  through a README licence row that names the model and carries the licence marker.",
        "- A repository the README says was downloaded from a third-party model site is recorded",
        "  with that provenance in its licence basis; the repository licence is the recorded",
        "  basis, not a separate model licence.",
        "",
    ]
    write("LICENCE_AUDIT.md", lines)

    # 5. Quality report
    lines = [
        "# Quality report (Phase 5.8, generated)",
        "",
        "Generated from `data/collection/ledger.json` and `data/collection/mapping.json`.",
        "A GLB only enters the collection after it parses as a valid GLB with at least one mesh",
        "and at least 1000 triangles; the counts below are the values recorded in the ledger.",
        "",
        "## Verification of every acquired vehicle",
        "",
    ]
    log = []
    for r in matched:
        glb = r["glb"]
        log.append([r["vehicle_id"], "valid (parsed)", glb.get("nodes"), glb.get("meshes"),
                    glb.get("triangles"), glb.get("materials"), glb.get("textures"),
                    glb.get("images"), r["images"], glb.get("sha256")])
    if matched:
        lines += table(["Vehicle", "GLB validation", "Nodes", "Meshes", "Triangles", "Materials",
                        "Textures", "Embedded images", "Stored photographs", "SHA-256"], log)
    else:
        lines += ["No production vehicle GLB is stored yet."]
    lines += [
        "",
        "`not recorded` (an empty cell) means the ledger row was written before Phase 5.8 added",
        "the materials / textures / images counters; it is not a zero.",
        "",
        "## Complete GLB collection quality",
        "",
    ]
    triangles = [int(rec.get("triangles") or 0) for rec in glb_records(ledger).values()]
    if triangles:
        triangles_sorted = sorted(triangles)
        lines += table(["Measure", "Value"], [
            ["Complete GLBs with a parsed triangle count", len(triangles_sorted)],
            ["Smallest triangle count", triangles_sorted[0]],
            ["Median triangle count", triangles_sorted[len(triangles_sorted) // 2]],
            ["Largest triangle count", triangles_sorted[-1]],
            ["Complete GLBs under 1000 triangles", sum(1 for t in triangles_sorted if t < 1000)],
            ["Partial vehicle models (outside the collection)", counts.get("partial_models", 0)],
            ["Rejected incomplete models", counts.get("rejected_incomplete_models", 0)],
        ])
    else:
        lines += ["No complete GLB is recorded."]
    lines += [
        "",
        "## Preview images",
        "",
        f"- Stored photographs: **{counts.get('images', 0)}** (real Commons photographs "
        f"{counts.get('real_photographs', 0)}, model preview images {counts.get('preview_images', 0)}).",
        "- A GLB taken from a source that ships its own preview image stores that image with the",
        "  model's licence; otherwise no preview is claimed.",
        "- The viewer's Vehicles tab shows a model with its own GLB even when it has no photograph.",
        "",
    ]
    write("QUALITY_REPORT.md", lines)

    print(f"phase 5.8 reports: {len(matched)} production matches, {len(missing)} catalog vehicles "
          f"without a production GLB; source cache {len(gh)} GitHub repositories, "
          f"{len(hf)} Hugging Face datasets, {len(sf)} Sketchfab models")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
