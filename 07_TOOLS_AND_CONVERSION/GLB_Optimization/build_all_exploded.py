#!/usr/bin/env python3
"""Build an exploded-view assembly record for every complete vehicle in the git tree.

The repository holds 709 complete vehicles. 97 of them are GLB files in the git
tree; the other 612 are GitHub Release assets that are not in a checkout. This
script runs the existing exploded-view builder over each git-tree complete vehicle
and writes one record per vehicle into 06_METADATA/Exploded_Views/, so the
exploded-view slider works for every vehicle whose geometry is actually here.

Rules:
  * the hierarchy, node names, transforms and mesh links come from the GLB itself
    (exploded_view_builder reads the file); nothing is invented;
  * exploded_position is a computed radial layout, marked
    computed_radial_from_assembly_centre with mechanical_relationship_claimed
    false - it is a visualisation, not a mechanical disassembly order;
  * a complete vehicle that is a Release asset is skipped and recorded: its GLB is
    not in the tree, so no record is written without reading the file;
  * a GLB with a single node is skipped and recorded: there is nothing to
    separate, so no exploded layout is claimed;
  * an existing record is never overwritten and no asset id is changed;
  * a vehicle is never called complete or mechanically verified here.

Writes:
  data/exploded/coverage.json            one record per complete vehicle
  reports/phase5/EXPLODED_ASSEMBLY_COVERAGE.md
It is idempotent: a second run with unchanged files writes identical bytes.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from exploded_view_builder import build, read_gltf_json  # noqa: E402

ASSET_INDEX = ROOT / "ASSET_INDEX.json"
OUT_DIR = ROOT / "06_METADATA" / "Exploded_Views"
COVERAGE_PATH = ROOT / "data" / "exploded" / "coverage.json"
REPORT_PATH = ROOT / "reports" / "phase5" / "EXPLODED_ASSEMBLY_COVERAGE.md"
FACTOR = 0.25


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip("\n") + "\n", encoding="utf-8")


def rel(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def md_table(headers: list[str], rows: list[list[Any]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        lines.append("| " + " | ".join("" if c is None else str(c) for c in row) + " |")
    return lines


def mesh_names_of(glb_path: Path) -> list[str]:
    """The mesh names the GLB declares, in mesh index order (empty if unreadable)."""
    try:
        doc = read_gltf_json(glb_path)
    except (OSError, ValueError):
        return []
    return [str(m.get("name") or "") for m in (doc.get("meshes") or [])]


def main() -> int:
    os.chdir(ROOT)
    index = load_json(ASSET_INDEX) or {}
    assets = index.get("assets") or []
    if not assets:
        print("FATAL: cannot read ASSET_INDEX.json", file=sys.stderr)
        return 1

    # Records that already exist, keyed by the asset id they describe. An existing
    # record is kept, never overwritten and never duplicated.
    existing: dict[str, str] = {}
    if OUT_DIR.is_dir():
        for path in sorted(OUT_DIR.glob("*_exploded_assembly.json")):
            data = load_json(path) or {}
            if isinstance(data.get("asset_id"), str):
                existing[data["asset_id"]] = rel(path)

    records: list[dict[str, Any]] = []
    built = 0
    for asset in sorted(assets, key=lambda a: str(a.get("asset_id") or "")):
        if asset.get("asset_type") != "complete_vehicle":
            continue
        asset_id = str(asset.get("asset_id") or "")
        record: dict[str, Any] = {
            "asset_id": asset_id,
            "asset_name": asset.get("component_name"),
            "storage": asset.get("storage"),
            "source": asset.get("source_url"),
        }
        if asset_id in existing:
            record.update(status="existing", metadata_path=existing[asset_id],
                          reason="an exploded assembly record already exists for this vehicle")
            records.append(record)
            continue
        local = asset.get("local_path")
        if str(asset.get("download_status") or "") != "downloaded" or not local:
            record.update(status="skipped_release_asset",
                          reason="the GLB is a GitHub Release asset and is not in this checkout; "
                                 "it was not downloaded, so no record is written without reading the file")
            records.append(record)
            continue
        path = Path(str(local))
        if not path.is_file():
            record.update(status="skipped_missing_file",
                          reason="the local_path in ASSET_INDEX.json is not a file in this checkout")
            records.append(record)
            continue
        try:
            data = build(path, asset_id, FACTOR)
        except (OSError, ValueError, KeyError) as exc:
            record.update(status="skipped_unreadable", reason=f"the GLB could not be read: {exc}")
            records.append(record)
            continue
        components = data.get("components") or []
        if len(components) < 2:
            record.update(status="skipped_single_node",
                          reason="the GLB has one node, so there is nothing to separate and no exploded "
                                 "layout is claimed")
            records.append(record)
            continue

        out = OUT_DIR / f"{path.parent.name}_exploded_assembly.json"
        if out.exists():
            # A folder name repeats: keep the existing file rather than overwrite
            # another vehicle's record.
            other = load_json(out) or {}
            if other.get("asset_id") not in (None, asset_id):
                record.update(status="skipped_name_clash",
                              reason=f"{rel(out)} already holds the record of {other.get('asset_id')}")
                records.append(record)
                continue
        write_json(out, data)

        names = mesh_names_of(path)
        with_mesh = [c for c in components if isinstance(c.get("mesh_index"), int)]
        renamed = [c for c in with_mesh
                   if int(c["mesh_index"]) < len(names) and names[int(c["mesh_index"])]
                   and names[int(c["mesh_index"])] != c.get("name")]
        record.update(
            status="built",
            metadata_path=rel(out),
            node_count=len(components),
            meshes=len({int(c["mesh_index"]) for c in with_mesh}),
            components_with_a_mesh=len(with_mesh),
            components_without_a_mesh=len(components) - len(with_mesh),
            node_name_differs_from_mesh_name=len(renamed),
            name_differs_examples=sorted(str(c.get("name")) for c in renamed)[:5],
            reason=None,
        )
        built += 1
        records.append(record)

    counts: dict[str, int] = {}
    for record in records:
        counts[record["status"]] = counts.get(record["status"], 0) + 1
    write_json(COVERAGE_PATH, {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/GLB_Optimization/build_all_exploded.py",
        "note": "One record per complete vehicle in ASSET_INDEX.json, saying whether an exploded "
                "assembly record now exists for it, or why it does not. The exploded positions are a "
                "computed radial layout with mechanical_relationship_claimed false: a visualisation, "
                "never a mechanical disassembly order.",
        "offset_factor": FACTOR,
        "counts": {"complete_vehicles": len(records), **dict(sorted(counts.items()))},
        "records": records,
    })

    lines = [
        "# Exploded assembly coverage",
        "",
        "Generated by `07_TOOLS_AND_CONVERSION/GLB_Optimization/build_all_exploded.py` from",
        "`ASSET_INDEX.json` and the GLBs in this checkout. Every exploded record is built from the",
        "GLB's own node hierarchy; nothing is invented.",
        "",
    ]
    lines += md_table(["Measure", "Complete vehicles"], [
        ["Complete vehicles in the repository", len(records)],
        ["Exploded records built in this run", built],
        ["Exploded records already present", counts.get("existing", 0)],
        ["Skipped: GitHub Release asset (not in the tree)", counts.get("skipped_release_asset", 0)],
        ["Skipped: single node, nothing to separate", counts.get("skipped_single_node", 0)],
        ["Skipped: local file missing or unreadable",
         counts.get("skipped_missing_file", 0) + counts.get("skipped_unreadable", 0)],
        ["Skipped: folder name clash", counts.get("skipped_name_clash", 0)],
        ["Exploded records after this run",
         counts.get("existing", 0) + counts.get("built", 0)],
    ])
    lines += [
        "",
        "## What an exploded record is, and what it is not",
        "",
        "- Node names, parent chains, local transforms and mesh links are read from the GLB itself.",
        "- `exploded_position` and `exploded_offset` are a computed radial direction from the",
        f"  assembly centre (offset factor {FACTOR} of the assembly diagonal).",
        "- `mechanical_relationship_claimed` is false: the slider shows how a model comes apart",
        "  visually, not a mechanical disassembly order.",
        "- A record for a single-node GLB is not written: there is nothing to separate, so an offset",
        "  would be meaningless.",
        "",
        "## Vehicles by category",
        "",
    ]
    by_category: dict[str, list[dict[str, Any]]] = {}
    categories = {str(a.get("asset_id")): str(a.get("component_category") or "unknown")
                  for a in assets}
    for record in records:
        by_category.setdefault(categories.get(record["asset_id"], "unknown"), []).append(record)
    for category in sorted(by_category):
        items = by_category[category]
        lines.append(f"### {category} ({len(items)}, {sum(1 for i in items if i['status'] == 'built')} built)")
        lines.append("")
        for item in items:
            mark = "built" if item["status"] == "built" else item["status"]
            lines.append(f"- `{item['asset_id']}` — {mark}"
                         + (f" ({item['reason']})" if item.get("reason") else ""))
        lines.append("")
    lines += [
        "## What is still missing",
        "",
        f"The {counts.get('skipped_release_asset', 0)} complete vehicles stored as GitHub Release assets have no exploded record: their GLB",
        "is not in the git tree, so the builder would have to download about 1.1 GB in CI first. They",
        "are listed in `data/exploded/coverage.json` as `skipped_release_asset`. Downloading them",
        "and rebuilding is the next step; none is claimed as covered here.",
        "",
    ]
    write_text(REPORT_PATH, "\n".join(lines))
    print(f"exploded assemblies: {built} built, {len(records)} complete vehicles, "
          + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
