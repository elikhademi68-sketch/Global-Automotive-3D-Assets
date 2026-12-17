#!/usr/bin/env python3
"""Validate and rebuild the Global-Automotive-3D-Assets repository.

Checks three groups:
  1. structure  - required root files/folders, asset folder conventions,
                  orphan binaries, oversize files, preview images;
  2. metadata   - required fields, allowed values, licence/attribution
                  consistency, referenced asset ids;
  3. binaries   - GLB container parse, sha256, triangle count, bounds.

With ``--write`` the script writes the computed values back into every
asset's metadata.json, regenerates ASSET_INDEX.json and VEHICLE_CATALOG.csv and
writes a README.md into each vehicle folder listed under 06_METADATA/Models/.

Exit codes: 0 = no errors, 1 = errors found, 2 = nothing to validate.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "07_TOOLS_AND_CONVERSION" / "GLB_Optimization"))
from glb_parser import GITHUB_HARD_BYTES, GITHUB_WARN_BYTES, parse_glb, summarise  # noqa: E402

ASSET_ROOTS = [
    "01_FOREIGN_VEHICLES",
    "02_IRAN_MARKET_VEHICLES",
    "03_GENERIC_AUTOMOTIVE_COMPONENTS",
    "04_CAD_ASSETS",
    "05_GLB_ASSETS",
]
REQUIRED_TOP_DIRS = ASSET_ROOTS + ["06_METADATA", "07_TOOLS_AND_CONVERSION", "08_DOCUMENTATION"]
REQUIRED_ROOT_FILES = [
    "README.md",
    "LICENSE",
    "CONTRIBUTING.md",
    "ASSET_INDEX.json",
    "VEHICLE_CATALOG.csv",
    "requirements.txt",
]
ALLOWED_ASSET_EXTENSIONS = {
    ".glb", ".gltf", ".bin", ".step", ".stp", ".iges", ".igs", ".obj", ".mtl",
    ".stl", ".fbx", ".blend", ".usdz", ".3mf", ".dxf", ".dwg",
}
ALLOWED_SIDE_FILES = {".json", ".md", ".txt", ".webp", ".jpg", ".jpeg", ".png", ".gif"}

# The component set every vehicle folder uses (01/02 vehicle structure).
VEHICLE_COMPONENTS = [
    "Exterior",
    "Interior",
    "Engine",
    "Transmission",
    "Chassis",
    "Suspension",
    "Braking_System",
    "Steering_System",
    "Electrical_System",
    "Fuel_System",
    "Cooling_System",
    "Exhaust_System",
    "HVAC_System",
    "Wheels_And_Tires",
    "Fasteners_And_Small_Parts",
]

REQUIRED_METADATA_KEYS = [
    "asset_id", "asset_type", "brand", "vehicle_model", "model_year",
    "vehicle_generation", "component_name", "component_category",
    "original_file_format", "converted_file_format", "source_url", "author",
    "license_type", "commercial_use_permitted", "file_size_bytes",
    "polygon_count", "texture_info", "units_and_dimensions", "accuracy_class",
    "compatibility", "download_status", "validation_status", "local_path",
    "sha256",
]
ALLOWED_ACCURACY = {"A", "B", "C", "D"}
ALLOWED_ASSET_TYPES = {"complete_vehicle", "component", "cad_assembly", "exploded_view"}
ALLOWED_DOWNLOAD_STATUS = {"downloaded", "external_storage", "external_link_only", "not_downloaded"}
ALLOWED_LICENSES = {
    "CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "MIT", "Apache-2.0",
    "Public-Domain", "External-Only-Unverified",
}
REQUIRED_VEHICLE_KEYS = [
    "vehicle_id", "brand", "model", "model_year", "market", "folder", "status",
    "brand_verified_asset_ids", "generic_proxy_asset_ids",
    "components_missing", "external_only_sources",
]


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.info: list[str] = []

    def error(self, message: str) -> None:
        self.errors.append(message)

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    def note(self, message: str) -> None:
        self.info.append(message)


def load_json(path: Path, report: Report) -> Any | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        report.error(f"{path.relative_to(ROOT)}: missing")
    except json.JSONDecodeError as exc:
        report.error(f"{path.relative_to(ROOT)}: invalid JSON ({exc})")
    return None


def rel(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def check_structure(report: Report) -> None:
    for name in REQUIRED_TOP_DIRS:
        if not (ROOT / name).is_dir():
            report.error(f"missing required directory: {name}/")
    for name in REQUIRED_ROOT_FILES:
        if not (ROOT / name).is_file():
            report.error(f"missing required root file: {name}")

    for path in ROOT.rglob("*"):
        if ".git" in path.parts or not path.is_file():
            continue
        size = path.stat().st_size
        if size > GITHUB_HARD_BYTES:
            report.error(f"{rel(path)}: {size} bytes exceeds GitHub's 100 MiB hard limit")
        elif size > GITHUB_WARN_BYTES:
            report.warn(f"{rel(path)}: {size} bytes is above GitHub's 50 MiB warning threshold")


def collect_asset_dirs(report: Report) -> list[Path]:
    asset_dirs: list[Path] = []
    for root_name in ASSET_ROOTS:
        root = ROOT / root_name
        if not root.is_dir():
            continue
        for meta_path in sorted(root.rglob("metadata.json")):
            if meta_path.parent == ROOT / root_name:
                report.warn(f"{rel(meta_path)}: metadata.json sits directly in {root_name}/; expected one folder per asset")
            asset_dirs.append(meta_path.parent)
    return asset_dirs


def validate_asset(asset_dir: Path, report: Report, write: bool) -> dict[str, Any] | None:
    meta_path = asset_dir / "metadata.json"
    meta = load_json(meta_path, report)
    if not isinstance(meta, dict):
        return None
    where = rel(meta_path)

    for key in REQUIRED_METADATA_KEYS:
        if key not in meta:
            report.error(f"{where}: missing required field '{key}'")

    asset_id = meta.get("asset_id")
    if not isinstance(asset_id, str) or not asset_id:
        report.error(f"{where}: asset_id must be a non-empty string")
    if meta.get("asset_type") not in ALLOWED_ASSET_TYPES:
        report.error(f"{where}: asset_type {meta.get('asset_type')!r} not in {sorted(ALLOWED_ASSET_TYPES)}")
    if meta.get("accuracy_class") not in ALLOWED_ACCURACY:
        report.error(f"{where}: accuracy_class {meta.get('accuracy_class')!r} must be one of A, B, C, D")
    if meta.get("license_type") not in ALLOWED_LICENSES:
        report.error(f"{where}: license_type {meta.get('license_type')!r} not in {sorted(ALLOWED_LICENSES)}")
    if not isinstance(meta.get("commercial_use_permitted"), bool):
        report.error(f"{where}: commercial_use_permitted must be true or false")
    if meta.get("download_status") not in ALLOWED_DOWNLOAD_STATUS:
        report.error(f"{where}: download_status {meta.get('download_status')!r} not in {sorted(ALLOWED_DOWNLOAD_STATUS)}")
    if meta.get("license_type") == "External-Only-Unverified" and meta.get("commercial_use_permitted") is True:
        report.error(f"{where}: cannot claim commercial_use_permitted=true with an unverified licence")
    if meta.get("license_type") == "CC-BY-4.0" and not meta.get("attribution_required"):
        report.warn(f"{where}: CC-BY-4.0 asset without attribution_required=true")

    component_category = meta.get("component_category")
    if isinstance(component_category, str):
        for segment in component_category.split("/"):
            if segment and segment[0].islower():
                report.warn(f"{where}: component_category folder '{segment}' should use Upper_Snake_Case")

    local_path_value = meta.get("local_path")
    preview_value = meta.get("preview_path")
    asset_file: Path | None = None

    if meta.get("download_status") == "downloaded":
        if not isinstance(local_path_value, str):
            report.error(f"{where}: downloaded asset needs a local_path")
        else:
            asset_file = ROOT / local_path_value
            if not asset_file.is_file():
                report.error(f"{where}: local_path does not exist: {local_path_value}")
                asset_file = None
            elif asset_file.parent != asset_dir:
                report.error(f"{where}: local_path must live in the same folder as metadata.json ({rel(asset_dir)}/…)")
            elif asset_file.suffix.lower() not in ALLOWED_ASSET_EXTENSIONS:
                report.error(f"{where}: unexpected asset extension {asset_file.suffix!r}")
        if not isinstance(preview_value, str):
            report.warn(f"{where}: downloaded asset without preview_path (no thumbnail)")
        elif not (ROOT / preview_value).is_file():
            report.error(f"{where}: preview_path does not exist: {preview_value}")
    elif meta.get("download_status") == "external_storage":
        url_value = meta.get("asset_url")
        if not isinstance(url_value, str) or "releases/download/" not in url_value:
            report.error(f"{where}: external_storage asset needs an asset_url pointing at a GitHub release download")
        if not meta.get("sha256"):
            report.error(f"{where}: external_storage asset needs its sha256 duplicate-detection hash")
        if meta.get("validation_status") not in {"valid", "valid_with_warnings"}:
            report.error(f"{where}: external_storage asset must carry a valid GLB validation status")
        if isinstance(preview_value, str) and not (ROOT / preview_value).is_file():
            report.error(f"{where}: preview_path does not exist: {preview_value}")
        if isinstance(local_path_value, str) and local_path_value:
            report.error(f"{where}: external_storage asset must not duplicate the GLB in the git tree (local_path must be null)")
    else:
        if not meta.get("source_url"):
            report.error(f"{where}: asset not downloaded needs a source_url so it can be retrieved")

    if asset_file is not None and asset_file.suffix.lower() == ".glb":
        glb = parse_glb(asset_file)
        if not glb.valid:
            for error in glb.errors:
                report.error(f"{rel(asset_file)}: {error}")
        for warning in glb.warnings:
            report.warn(f"{rel(asset_file)}: {warning}")
        if write:
            meta["file_size_bytes"] = glb.size_bytes
            meta["polygon_count"] = glb.triangles or None
            meta["polygon_count_note"] = (
                "Triangle count computed from the GLB accessors by "
                "07_TOOLS_AND_CONVERSION/Validation/validate_repo.py (mode-aware: triangles/strip/fan)."
            )
            meta["sha256"] = glb.sha256
            meta["validation_status"] = (
                "invalid" if not glb.valid else ("valid_with_warnings" if glb.warnings else "valid")
            )
            meta["glb_report"] = summarise(glb)
            meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    elif asset_file is not None and write and meta.get("validation_status") in {"pending_ci", "invalid"}:
        meta["validation_status"] = "not_checked_not_glb"
        meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Side files in the asset folder must be known types only.
    for child in asset_dir.iterdir():
        if child.is_file() and child.suffix.lower() not in ALLOWED_SIDE_FILES and child.suffix.lower() not in ALLOWED_ASSET_EXTENSIONS:
            report.warn(f"{rel(child)}: unexpected file type in an asset folder")

    meta["_metadata_path"] = rel(meta_path)
    return meta


def check_orphans(asset_metas: list[dict[str, Any]], report: Report) -> None:
    referenced = set()
    for meta in asset_metas:
        for key in ("local_path", "original_local_path"):
            value = meta.get(key)
            if isinstance(value, str):
                referenced.add((ROOT / value).resolve())
    for root_name in ASSET_ROOTS:
        root = ROOT / root_name
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            if path.suffix.lower() in ALLOWED_ASSET_EXTENSIONS and path.resolve() not in referenced:
                report.error(f"{rel(path)}: asset file is not referenced by any metadata.json")


def validate_vehicles(asset_metas: list[dict[str, Any]], report: Report, write: bool) -> list[dict[str, Any]]:
    models_dir = ROOT / "06_METADATA" / "Models"
    known_ids = {m.get("asset_id") for m in asset_metas}
    vehicles: list[dict[str, Any]] = []
    if not models_dir.is_dir():
        report.error("missing required directory: 06_METADATA/Models/")
        return vehicles

    for record_path in sorted(models_dir.glob("*.json")):
        record = load_json(record_path, report)
        if not isinstance(record, dict):
            continue
        where = rel(record_path)
        for key in REQUIRED_VEHICLE_KEYS:
            if key not in record:
                report.error(f"{where}: missing required field '{key}'")
        for key in ("brand_verified_asset_ids", "generic_proxy_asset_ids"):
            for asset_id in record.get(key) or []:
                if asset_id not in known_ids:
                    report.error(f"{where}: {key} references unknown asset_id {asset_id!r}")
        for component in record.get("components_missing") or []:
            if component not in VEHICLE_COMPONENTS:
                report.warn(f"{where}: components_missing contains unknown component {component!r}")
        vehicles.append(record)

        folder_value = record.get("folder")
        if not isinstance(folder_value, str):
            continue
        vehicle_dir = ROOT / folder_value
        if write:
            vehicle_dir.mkdir(parents=True, exist_ok=True)
            (vehicle_dir / "README.md").write_text(render_vehicle_readme(record), encoding="utf-8")
        elif not vehicle_dir.is_dir():
            report.warn(f"{where}: vehicle folder {folder_value}/ does not exist yet (run with --write)")
    return vehicles


def render_vehicle_readme(record: dict[str, Any]) -> str:
    brand = record.get("brand", "")
    model = record.get("model", "")
    year = record.get("model_year")
    year_text = str(year) if year not in (None, "") else "year not specified"
    status = record.get("status", "unknown")
    verified = record.get("brand_verified_asset_ids") or []
    proxies = record.get("generic_proxy_asset_ids") or []
    missing = record.get("components_missing") or VEHICLE_COMPONENTS
    present = [c for c in VEHICLE_COMPONENTS if c not in missing]
    external = record.get("external_only_sources") or []

    lines: list[str] = []
    lines.append(f"# {brand} {model} — {year_text}")
    lines.append("")
    lines.append(f"Status: **{status}**")
    lines.append("")
    lines.append("| Field | Value |")
    lines.append("| --- | --- |")
    lines.append(f"| Market | {record.get('market', 'n/a')} |")
    lines.append(f"| Generation | {record.get('generation') or 'not specified'} |")
    lines.append(f"| Brand-verified assets | {len(verified)} |")
    lines.append(f"| Generic visual proxies | {len(proxies)} |")
    lines.append(f"| Components present | {len(present)} of {len(VEHICLE_COMPONENTS)} |")
    lines.append("")
    lines.append("## Components")
    lines.append("")
    lines.append("| Component | Status |")
    lines.append("| --- | --- |")
    for component in VEHICLE_COMPONENTS:
        lines.append(f"| {component} | {'present' if component in present else 'missing'} |")
    lines.append("")
    if verified or proxies:
        lines.append("## Assets in this repository")
        lines.append("")
        for asset_id in verified:
            lines.append(f"- `{asset_id}` — brand-verified")
        for asset_id in proxies:
            lines.append(f"- `{asset_id}` — generic visual proxy (accuracy class D; not a replica of this vehicle)")
        lines.append("")
    if external:
        lines.append("## External-only sources (not stored here)")
        lines.append("")
        lines.append("These are search or catalogue links only. No file has been downloaded, and")
        lines.append("redistribution rights have not been verified for any model found there.")
        lines.append("")
        lines.append("| Source | Link | Note |")
        lines.append("| --- | --- | --- |")
        for item in external:
            lines.append(f"| {item.get('source', '')} | <{item.get('url', '')}> | {item.get('note', '')} |")
        lines.append("")
    if record.get("notes"):
        lines.append("## Notes")
        lines.append("")
        lines.append(str(record["notes"]))
        lines.append("")
    lines.append("<!-- Generated from 06_METADATA/Models by validate_repo.py --write. Edit the JSON record, not this file. -->")
    lines.append("")
    return "\n".join(lines)


def write_index(vehicles: list[dict[str, Any]], asset_metas: list[dict[str, Any]], report: Report) -> None:
    def count_by(key: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        for meta in asset_metas:
            value = str(meta.get(key))
            counts[value] = counts.get(value, 0) + 1
        return dict(sorted(counts.items()))

    assets = []
    total_bytes = 0
    total_triangles = 0
    for meta in sorted(asset_metas, key=lambda m: str(m.get("asset_id"))):
        size_bytes = meta.get("file_size_bytes") or 0
        triangles = meta.get("polygon_count") or 0
        if meta.get("download_status") == "downloaded":
            total_bytes += size_bytes
            total_triangles += triangles
        assets.append({
            "asset_id": meta.get("asset_id"),
            "asset_type": meta.get("asset_type"),
            "brand": meta.get("brand"),
            "vehicle_model": meta.get("vehicle_model"),
            "component_name": meta.get("component_name"),
            "component_category": meta.get("component_category"),
            "accuracy_class": meta.get("accuracy_class"),
            "license_type": meta.get("license_type"),
            "commercial_use_permitted": meta.get("commercial_use_permitted"),
            "attribution_required": meta.get("attribution_required"),
            "original_file_format": meta.get("original_file_format"),
            "converted_file_format": meta.get("converted_file_format"),
            "download_status": meta.get("download_status"),
            "validation_status": meta.get("validation_status"),
            "file_size_bytes": meta.get("file_size_bytes"),
            "polygon_count": meta.get("polygon_count"),
            "sha256": meta.get("sha256"),
            "source_url": meta.get("source_url"),
            "local_path": meta.get("local_path"),
            "storage": meta.get("storage"),
            "asset_url": meta.get("asset_url"),
            "preview_path": meta.get("preview_path"),
            "metadata_path": meta.get("_metadata_path"),
        })

    index = {
        "schema_version": "1.0",
        "repository": "Global-Automotive-3D-Assets",
        "generated_by": "07_TOOLS_AND_CONVERSION/Validation/validate_repo.py --write",
        "summary": {
            "total_assets": len(assets),
            "by_download_status": count_by("download_status"),
            "by_accuracy_class": count_by("accuracy_class"),
            "by_license_type": count_by("license_type"),
            "by_asset_type": count_by("asset_type"),
            "by_component_category": count_by("component_category"),
            "by_original_file_format": count_by("original_file_format"),
            "downloaded_assets_bytes": total_bytes,
            "downloaded_assets_triangles": total_triangles,
            "commercial_use_permitted_true": sum(
                1 for m in asset_metas if m.get("commercial_use_permitted") is True
            ),
            "vehicle_records": len(vehicles),
            "vehicles_with_brand_verified_assets": sum(
                1 for v in vehicles if v.get("brand_verified_asset_ids")
            ),
        },
        "assets": assets,
    }
    out = ROOT / "ASSET_INDEX.json"
    out.write_text(json.dumps(index, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    report.note(f"wrote {rel(out)} ({len(assets)} assets)")
    write_asset_table(assets, report)
    write_readme_stats(index, report)


def write_catalog(vehicles: list[dict[str, Any]], report: Report) -> None:
    out = ROOT / "VEHICLE_CATALOG.csv"
    columns = [
        "vehicle_id", "brand", "model", "model_year", "generation", "market",
        "folder", "status", "brand_verified_assets", "generic_visual_proxies",
        "components_missing_count", "components_missing", "external_link_only_sources",
        "notes",
    ]
    with out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for record in sorted(vehicles, key=lambda v: str(v.get("vehicle_id"))):
            missing = record.get("components_missing") or VEHICLE_COMPONENTS
            writer.writerow({
                "vehicle_id": record.get("vehicle_id", ""),
                "brand": record.get("brand", ""),
                "model": record.get("model", ""),
                "model_year": record.get("model_year", ""),
                "generation": record.get("generation") or "",
                "market": record.get("market", ""),
                "folder": record.get("folder", ""),
                "status": record.get("status", ""),
                "brand_verified_assets": ";".join(record.get("brand_verified_asset_ids") or []),
                "generic_visual_proxies": ";".join(record.get("generic_proxy_asset_ids") or []),
                "components_missing_count": len(missing),
                "components_missing": ";".join(missing),
                "external_link_only_sources": ";".join(
                    str(item.get("source", "")) for item in (record.get("external_only_sources") or [])
                ),
                "notes": record.get("notes", ""),
            })
    report.note(f"wrote {rel(out)} ({len(vehicles)} vehicles)")


README_STATS_START = "<!-- STATS:START -->"
README_STATS_END = "<!-- STATS:END -->"


def write_asset_table(assets: list[dict[str, Any]], report: Report) -> None:
    """Write 08_DOCUMENTATION/ASSET_TABLE.md from the index entries."""
    out = ROOT / "08_DOCUMENTATION" / "ASSET_TABLE.md"
    lines = [
        "# Asset table (generated)",
        "",
        "> Generated by `07_TOOLS_AND_CONVERSION/Validation/validate_repo.py --write`. Do not edit by hand.",
        "",
        f"Total: **{len(assets)}** assets. Machine-readable copy: `ASSET_INDEX.json`.",
        "",
        "| Asset id | Name | Category | Accuracy | Licence | Format | Size (bytes) | Triangles | Source |",
        "| --- | --- | --- | :---: | --- | --- | ---: | ---: | --- |",
    ]
    for asset in assets:
        name = str(asset.get("component_name") or asset.get("vehicle_model") or asset.get("asset_id") or "")
        name = name.replace("|", "/")
        source = asset.get("source_url") or ""
        size = asset.get("file_size_bytes")
        triangles = asset.get("polygon_count")
        lines.append(
            "| `{id}` | {name} | {category} | {accuracy} | {licence} | {fmt} | {size} | {triangles} | {source} |".format(
                id=asset.get("asset_id"),
                name=name,
                category=asset.get("component_category") or "",
                accuracy=asset.get("accuracy_class") or "",
                licence=asset.get("license_type") or "",
                fmt=asset.get("original_file_format") or "",
                size="" if size is None else f"{size:,}",
                triangles="" if triangles is None else f"{triangles:,}",
                source=f"<{source}>" if source else "",
            )
        )
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    report.note(f"wrote {rel(out)} ({len(assets)} rows)")


def write_readme_stats(index: dict[str, Any], report: Report) -> None:
    """Rewrite the statistics table in README.md between the STATS markers."""
    readme = ROOT / "README.md"
    if not readme.is_file():
        return
    text = readme.read_text(encoding="utf-8")
    start = text.find(README_STATS_START)
    end = text.find(README_STATS_END)
    if start == -1 or end == -1 or end < start:
        report.warn("README.md has no <!-- STATS:START --> / <!-- STATS:END --> markers; stats block not updated")
        return
    summary = index.get("summary") or {}
    by_category = summary.get("by_component_category") or {}
    by_licence = summary.get("by_license_type") or {}
    by_accuracy = summary.get("by_accuracy_class") or {}
    by_type = summary.get("by_asset_type") or {}
    by_status = summary.get("by_download_status") or {}
    total_bytes = int(summary.get("downloaded_assets_bytes") or 0)
    lines = [
        README_STATS_START,
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        f"| Stored 3D assets | **{summary.get('total_assets', 0)}** |",
        f"| Complete vehicles | {by_type.get('complete_vehicle', 0)} |",
        f"| Individual components | {by_type.get('component', 0)} |",
        f"| CAD assemblies / exploded views | {by_type.get('cad_assembly', 0) + by_type.get('exploded_view', 0)} |",
        f"| In git tree / GitHub Release assets / external links | {by_status.get('downloaded', 0)} / {by_status.get('external_storage', 0)} / {by_status.get('external_link_only', 0)} |",
        f"| Total size of stored files | {total_bytes:,} bytes (about {total_bytes / 1000000:.1f} MB) |",
        f"| Total triangles | {int(summary.get('downloaded_assets_triangles') or 0):,} |",
        f"| Assets with commercial use permitted | {summary.get('commercial_use_permitted_true', 0)} |",
        "| Licence mix | " + ", ".join(f"{k}: {v}" for k, v in by_licence.items()) + " |",
        "| Accuracy classes | " + ", ".join(f"{k}: {v}" for k, v in by_accuracy.items()) + " |",
        f"| Categories populated | {len([k for k, v in by_category.items() if v])} |",
        f"| Vehicle catalog records | {summary.get('vehicle_records', 0)} |",
        f"| Vehicles with brand-verified assets | {summary.get('vehicles_with_brand_verified_assets', 0)} |",
        "",
        "| Component category | Assets |",
        "| --- | ---: |",
    ]
    for name, count in by_category.items():
        lines.append(f"| {name} | {count} |")
    lines += ["", README_STATS_END]
    block = "\n".join(lines)
    readme.write_text(text[:start] + block + text[end + len(README_STATS_END):], encoding="utf-8")
    report.note("README.md stats block regenerated")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate the asset repository and rebuild its index.")
    parser.add_argument("--write", action="store_true", help="write computed values, ASSET_INDEX.json, VEHICLE_CATALOG.csv and vehicle READMEs")
    parser.add_argument("--json", action="store_true", help="print the machine-readable report at the end")
    args = parser.parse_args(argv)

    report = Report()
    check_structure(report)
    asset_dirs = collect_asset_dirs(report)
    if not asset_dirs:
        report.error("no asset metadata.json files found under 01–05")
        print("nothing to validate", file=sys.stderr)
        return 2

    asset_metas: list[dict[str, Any]] = []
    seen_ids: dict[str, str] = {}
    for asset_dir in asset_dirs:
        meta = validate_asset(asset_dir, report, args.write)
        if meta is None:
            continue
        asset_id = meta.get("asset_id")
        if isinstance(asset_id, str):
            if asset_id in seen_ids:
                report.error(f"{meta.get('_metadata_path')}: duplicate asset_id {asset_id!r} (also in {seen_ids[asset_id]})")
            else:
                seen_ids[asset_id] = meta.get("_metadata_path", "")
        asset_metas.append(meta)

    check_orphans(asset_metas, report)
    vehicles = validate_vehicles(asset_metas, report, args.write)

    if args.write:
        write_index(vehicles, asset_metas, report)
        write_catalog(vehicles, report)
        report.note("vehicle README.md files regenerated from 06_METADATA/Models")

    print(f"assets: {len(asset_metas)} | vehicles: {len(vehicles)} | errors: {len(report.errors)} | warnings: {len(report.warnings)}")
    for note in report.info:
        print(f"  note: {note}")
    for warning in report.warnings:
        print(f"  warn: {warning}")
    for error in report.errors:
        print(f"  ERROR: {error}")
    if args.json:
        print(json.dumps({"errors": report.errors, "warnings": report.warnings, "notes": report.info}, indent=2))
    return 1 if report.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
