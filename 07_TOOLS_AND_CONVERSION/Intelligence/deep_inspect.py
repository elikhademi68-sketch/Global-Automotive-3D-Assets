#!/usr/bin/env python3
"""Deep inspection of every stored GLB: geometry, hierarchy, classification, duplicates.

For each asset in ASSET_INDEX.json:
  * a GLB stored in the git tree (local_path) is parsed here with glb_parser;
  * a GLB stored as a GitHub Release asset is not downloaded in this pass: its
    recorded glb_report (metadata.json, written by the validator when it was
    acquired) is used and flagged `release_asset_metadata_only`, not re-inspected;
  * an asset with no GLB is flagged `no_glb`.

The inspection records the mesh hierarchy (scene roots, nodes, meshes), triangles,
vertices, materials, textures, images, bounding box size and the disconnected
scene roots (roots - 1). Classification uses the recorded asset_type as metadata
evidence and the geometry as confirmation, with a confidence score; it never
calls a file a complete vehicle from its name alone. Exact duplicate SHA-256
hashes and near-duplicate geometry signatures (triangles rounded to 1 %, mesh,
material and texture counts, bounding box rounded to 1 cm) are grouped.

Writes data/inspection/index.json and reports/phase5_7/DEEP_INSPECTION_REPORT.md.
"""
from __future__ import annotations

import json
import struct
import sys
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "07_TOOLS_AND_CONVERSION" / "GLB_Optimization"))
from glb_parser import parse_glb  # noqa: E402

INDEX = ROOT / "ASSET_INDEX.json"
OUT = ROOT / "data" / "inspection" / "index.json"
REPORTS = ROOT / "reports" / "phase5_7"
MISSING_FIELDS = ("generation", "engine", "transmission", "oem_part_number")


def scene_roots(path: Path) -> tuple[int | None, list[str]]:
    try:
        data = path.read_bytes()
        if data[:4] != b"glTF":
            return None, ["not a binary glTF container"]
        length, ctype = struct.unpack_from("<II", data, 12)
        if ctype != 0x4E4F534A:
            return None, ["first GLB chunk is not JSON"]
        gltf = json.loads(data[20:20 + length].decode("utf-8").rstrip("\x00 "))
        scenes = gltf.get("scenes") or []
        if not scenes:
            return 0, ["no glTF scene"]
        return len(scenes[0].get("nodes") or []), [f"scene[0].nodes = {len(scenes[0].get('nodes') or [])}"]
    except Exception as exc:  # noqa: BLE001
        return None, [f"scene roots unreadable: {exc}"]


def classify(meta: dict[str, Any], report: Any | None, roots: int | None) -> dict[str, Any]:
    asset_type = str(meta.get("asset_type") or "")
    if report is None:
        return {"classification": "unclassified", "confidence": "low",
                "evidence": ["no GLB geometry was available to inspect", f"asset_type: {asset_type or 'null'}"]}
    tris = report.triangles if report.valid else None
    meshes = report.meshes
    evidence = [f"asset_type field: {asset_type or 'null'}",
                f"geometry ({getattr(report, 'source_label', 'glb_parser on the git-tree GLB')}): "
                f"valid={report.valid}, meshes={meshes}, triangles={tris}, nodes={report.nodes}",
                f"scene roots: {roots}"]
    if not report.valid:
        return {"classification": "unclassified", "confidence": "low",
                "evidence": evidence + ["the GLB did not parse cleanly, so no classification is made"]}
    if asset_type == "complete_vehicle":
        strong = meshes >= 2 and (tris or 0) >= 2000
        return {"classification": "complete_vehicle", "confidence": "high" if strong else "medium",
                "evidence": evidence + ["recorded asset_type complete_vehicle confirmed by multi-mesh geometry"
                                        if strong else "recorded asset_type complete_vehicle; geometry is single-mesh or "
                                                       "under 2000 triangles, so the classification rests on metadata with medium confidence"]}
    if asset_type == "component":
        return {"classification": "individual_component", "confidence": "high",
                "evidence": evidence + [f"recorded component category: {meta.get('component_category')}",
                                        "a component asset is an individual part, not a complete vehicle"]}
    return {"classification": "unclassified", "confidence": "low",
            "evidence": evidence + ["asset_type is neither complete_vehicle nor component"]}


def main() -> int:
    index = json.loads(INDEX.read_text(encoding="utf-8"))
    assets = index.get("assets") or []
    records: list[dict[str, Any]] = []
    by_sha: dict[str, list[str]] = defaultdict(list)
    by_signature: dict[str, list[str]] = defaultdict(list)
    for asset in assets:
        asset_id = str(asset.get("asset_id") or "")
        meta_path = ROOT / str(asset.get("metadata_path") or "")
        meta: dict[str, Any] = {}
        if meta_path.is_file():
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                meta = {}
        local = asset.get("local_path")
        path = ROOT / str(local) if local else None
        report = None
        inspected = "no_glb"
        notes: list[str] = []
        if path and path.is_file():
            inspected = "git_tree_glb"
            report = parse_glb(path)
        elif asset.get("storage") == "github_release" or asset.get("asset_url"):
            inspected = "release_asset_metadata_only"
            recorded = meta.get("glb_report") or {}
            if recorded.get("valid"):
                report = SimpleNamespace(
                    valid=True, triangles=recorded.get("triangles"), meshes=recorded.get("meshes"),
                    nodes=recorded.get("nodes"), textures=recorded.get("textures"),
                    images=recorded.get("images"), materials=recorded.get("materials"),
                    extensions_used=recorded.get("extensions_used") or [],
                    generator=recorded.get("generator"), bounds_min=None, bounds_max=None,
                    source_label="recorded metadata.json glb_report, not re-inspected")
            notes.append("The GLB is a GitHub Release asset and was not downloaded for this pass; "
                         "the recorded glb_report from metadata.json is used without re-inspection.")
        classification = classify(meta, report, None)
        roots = None
        root_evidence: list[str] = []
        if path and path.is_file():
            roots, root_evidence = scene_roots(path)
            if classification["classification"] != "unclassified":
                classification["evidence"] = classification["evidence"][:-1] + root_evidence + [classification["evidence"][-1]]
        if inspected == "release_asset_metadata_only" and size is None:
            units = meta.get("units_and_dimensions") or {}
            dims = units.get("documented_dimensions_m") or units.get("dimensions_m") or {}
            if isinstance(dims, dict) and {"x", "y", "z"} <= set(dims):
                size = {k: round(float(dims[k]), 4) for k in ("x", "y", "z")}
        size = None
        source_tris = None
        if report is not None:
            source_tris = report.triangles
            size = {"x": round(report.bounds_max[0] - report.bounds_min[0], 4),
                    "y": round(report.bounds_max[1] - report.bounds_min[1], 4),
                    "z": round(report.bounds_max[2] - report.bounds_min[2], 4)} if report.valid and report.bounds_min else None
        elif inspected == "release_asset_metadata_only":
            rep = meta.get("glb_report") or {}
            source_tris = rep.get("triangles")
            units = meta.get("units_and_dimensions") or {}
            dims = units.get("documented_dimensions_m") or units.get("dimensions_m") or {}
            if isinstance(dims, dict) and {"x", "y", "z"} <= set(dims):
                size = {k: round(float(dims[k]), 4) for k in ("x", "y", "z")}
        quantized = bool(report is not None and "KHR_mesh_quantization" in (report.extensions_used or []))
        quality = {
            "valid": bool(report.valid) if report is not None else meta.get("validation_status") == "valid",
            "has_bounds": bool(size),
            "has_textures": bool((report.textures if report is not None else (meta.get("glb_report") or {}).get("textures"))),
            "has_materials": bool((report.materials if report is not None else (meta.get("glb_report") or {}).get("materials"))),
            "has_preview": bool(asset.get("preview_path") and (ROOT / str(asset.get("preview_path"))).is_file()),
        }
        missing = [field for field in MISSING_FIELDS if not meta.get(field)] if str(meta.get("asset_type")) == "complete_vehicle" else []
        record = {
            "asset_id": asset_id,
            "asset_type": meta.get("asset_type"),
            "classification": classification["classification"],
            "confidence": classification["confidence"],
            "classification_evidence": classification["evidence"],
            "inspected": inspected,
            "inspection_notes": notes,
            "triangles": report.triangles if report is not None else source_tris,
            "triangles_source": "glb_parser on the git-tree GLB" if report is not None else ("metadata glb_report" if source_tris is not None else None),
            "meshes": report.meshes if report is not None else (meta.get("glb_report") or {}).get("meshes"),
            "nodes": report.nodes if report is not None else (meta.get("glb_report") or {}).get("nodes"),
            "scene_roots": roots,
            "disconnected_root_count": (roots - 1) if isinstance(roots, int) and roots > 0 else 0,
            "materials": report.materials if report is not None else (meta.get("glb_report") or {}).get("materials"),
            "textures": report.textures if report is not None else (meta.get("glb_report") or {}).get("textures"),
            "images": report.images if report is not None else (meta.get("glb_report") or {}).get("images"),
            "size_model_units": size,
            "quantized_bounds": quantized,
            "generator": report.generator if report is not None else (meta.get("glb_report") or {}).get("generator"),
            "quality": quality,
            "missing_information": missing,
            "sha256": asset.get("sha256"),
            "duplicate_of": None,
            "near_duplicates": [],
        }
        records.append(record)
        sha = record["sha256"]
        if sha:
            by_sha[str(sha)].append(asset_id)
        if size and record["triangles"] is not None:
            signature = "|".join(str(v) for v in (
                round(record["triangles"] / 50.0), record["meshes"], record["materials"], record["textures"],
                round(size["x"], 2), round(size["y"], 2), round(size["z"], 2)))
            by_signature[signature].append(asset_id)
    for sha, ids in by_sha.items():
        if len(ids) > 1:
            for asset_id in ids:
                rec = next(r for r in records if r["asset_id"] == asset_id)
                rec["duplicate_of"] = [other for other in ids if other != asset_id]
    near_groups = [{"signature": sig, "assets": ids} for sig, ids in sorted(by_signature.items()) if len(ids) > 1]
    for group in near_groups:
        for asset_id in group["assets"]:
            rec = next(r for r in records if r["asset_id"] == asset_id)
            rec["near_duplicates"] = [other for other in group["assets"] if other != asset_id]
    counts = {
        "assets": len(records),
        "inspected_git_tree": sum(1 for r in records if r["inspected"] == "git_tree_glb"),
        "release_metadata_only": sum(1 for r in records if r["inspected"] == "release_asset_metadata_only"),
        "no_glb": sum(1 for r in records if r["inspected"] == "no_glb"),
        "by_classification": dict(sorted(defaultdict(int, {k: sum(1 for r in records if r["classification"] == k) for k in {r["classification"] for r in records}}).items())),
        "by_confidence": {k: sum(1 for r in records if r["confidence"] == k) for k in ("high", "medium", "low")},
        "exact_duplicate_groups": sum(1 for ids in by_sha.values() if len(ids) > 1),
        "near_duplicate_groups": len(near_groups),
        "with_disconnected_roots": sum(1 for r in records if r["disconnected_root_count"]),
        "with_missing_information": sum(1 for r in records if r["missing_information"]),
        "valid_glb": sum(1 for r in records if r["quality"]["valid"]),
        "with_textures": sum(1 for r in records if r["quality"]["has_textures"]),
        "with_preview": sum(1 for r in records if r["quality"]["has_preview"]),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Intelligence/deep_inspect.py",
        "note": "Deep GLB inspection. Git-tree GLBs were parsed here (glb_parser); GitHub Release GLBs were not downloaded and use their recorded glb_report, flagged release_asset_metadata_only. Classification combines the recorded asset_type with geometry and carries a confidence score; a complete vehicle is never claimed from a file name alone.",
        "counts": counts,
        "records": records,
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (OUT.parent / "classes.json").write_text(json.dumps({
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Intelligence/deep_inspect.py",
        "note": "Compact classification map for the viewer; the full evidence is in data/inspection/index.json.",
        "counts": {"by_classification": counts["by_classification"], "by_confidence": counts["by_confidence"],
                   "assets": counts["assets"]},
        "assets": {
            r["asset_id"]: {
                "classification": r["classification"], "confidence": r["confidence"],
                "inspected": r["inspected"], "triangles": r["triangles"], "meshes": r["meshes"],
                "scene_roots": r["scene_roots"], "size": r["size_model_units"],
                "near_duplicates": r["near_duplicates"], "duplicate_of": r["duplicate_of"] or [],
                "missing": r["missing_information"], "quality": r["quality"],
            }
            for r in records
        },
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = ["# Deep GLB inspection report (generated)", "",
             "Generated by `07_TOOLS_AND_CONVERSION/Intelligence/deep_inspect.py`.", "",
             "| Measure | Value |", "| --- | --- |"]
    for key in ("assets", "inspected_git_tree", "release_metadata_only", "no_glb", "exact_duplicate_groups",
                "near_duplicate_groups", "with_disconnected_roots", "with_missing_information", "valid_glb",
                "with_textures", "with_preview"):
        lines.append(f"| {key} | {counts[key]} |")
    lines += ["", "## By classification", ""]
    for key, value in counts["by_classification"].items():
        lines.append(f"- {key}: {value}")
    lines += ["", "## By confidence", ""]
    for key, value in counts["by_confidence"].items():
        lines.append(f"- {key}: {value}")
    lines += ["", "## Near-duplicate groups", ""]
    for group in near_groups[:40]:
        lines.append(f"- {' , '.join(group['assets'])} (signature {group['signature']})")
    if not near_groups:
        lines.append("- None: no two assets share the geometry signature.")
    lines += ["", "A near-duplicate is the same triangle count (rounded to 50), mesh, material and texture counts and a",
              "bounding box rounded to 1 cm. It is a possible reuse, not a duplicate file: exact duplicates are the same",
              "SHA-256. Classification confidence is `high` when the recorded asset_type is confirmed by multi-mesh",
              "geometry, `medium` for a single-mesh or low-triangle complete vehicle, `low` when unclassified.", ""]
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "DEEP_INSPECTION_REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"deep inspect: {counts['assets']} assets, {counts['inspected_git_tree']} parsed, "
          f"{counts['release_metadata_only']} release metadata only, near-duplicate groups {counts['near_duplicate_groups']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
