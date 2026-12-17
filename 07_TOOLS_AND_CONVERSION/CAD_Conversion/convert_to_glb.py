#!/usr/bin/env python3
"""Convert mesh/CAD files to GLB with trimesh, without touching the original.

Usage:
    python3 convert_to_glb.py INPUT --out-dir converted [--json]

Supported inputs: .glb, .gltf, .obj, .stl, .ply, .off, .dae (what trimesh can load).
STEP/IGES are NOT supported by trimesh; the script says so and exits with code 3
(use the Blender script or FreeCAD/OpenCascade for those).

The script:
  * refuses to overwrite the input or an existing output;
  * writes the GLB into --out-dir under the same stem;
  * prints a manifest with source format, output size, triangles and bounds;
  * makes no engineering claims: a converted mesh is visual geometry only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

MESH_SUFFIXES = {".glb", ".gltf", ".obj", ".stl", ".ply", ".off", ".dae"}
CAD_SUFFIXES = {".step", ".stp", ".iges", ".igs"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Convert a mesh file to GLB while preserving the original.")
    parser.add_argument("input", help="input mesh file")
    parser.add_argument("--out-dir", default="converted", help="directory for the GLB output")
    parser.add_argument("--rename", default=None, help="output filename (default: <input stem>.glb)")
    parser.add_argument("--json", action="store_true", help="print the manifest as JSON only")
    args = parser.parse_args(argv)

    source = Path(args.input)
    if not source.is_file():
        print(f"error: input not found: {source}", file=sys.stderr)
        return 2

    suffix = source.suffix.lower()
    if suffix in CAD_SUFFIXES:
        print(
            f"error: {suffix} is a B-Rep CAD format; trimesh cannot tessellate it. "
            "Use Blender (07_TOOLS_AND_CONVERSION/Blender_Scripts/blender_asset_toolkit.py) "
            "or FreeCAD/OpenCascade, and keep the original CAD file untouched.",
            file=sys.stderr,
        )
        return 3
    if suffix not in MESH_SUFFIXES:
        print(f"error: unsupported input format {suffix!r} (supported: {sorted(MESH_SUFFIXES)})", file=sys.stderr)
        return 3

    try:
        import trimesh  # noqa: PLC0415 - optional dependency
    except ImportError:
        print("error: trimesh is not installed (pip install -r requirements.txt)", file=sys.stderr)
        return 4

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    output = out_dir / (args.rename or f"{source.stem}.glb")
    if output.resolve() == source.resolve():
        print("error: output would overwrite the original; choose another --out-dir", file=sys.stderr)
        return 5
    if output.exists():
        print(f"error: output already exists: {output}", file=sys.stderr)
        return 5

    scene_or_mesh = trimesh.load(source, force="scene")
    scene = scene_or_mesh if isinstance(scene_or_mesh, trimesh.Scene) else trimesh.Scene(scene_or_mesh)
    if not scene.geometry:
        print("error: the file loaded but contains no geometry", file=sys.stderr)
        return 6

    glb_bytes = scene.export(file_type="glb")
    if not isinstance(glb_bytes, (bytes, bytearray)):
        print("error: trimesh did not return GLB bytes", file=sys.stderr)
        return 6
    output.write_bytes(bytes(glb_bytes))

    triangles = 0
    for geometry in scene.geometry.values():
        try:
            triangles += int(geometry.faces.shape[0])
        except Exception:  # noqa: BLE001
            pass

    manifest = {
        "input": str(source),
        "input_format": suffix.lstrip("."),
        "output": str(output),
        "output_format": "glb",
        "output_bytes": int(len(glb_bytes)),
        "meshes": len(scene.geometry),
        "triangles": triangles,
        "bounds": {
            "min": [round(float(v), 6) for v in scene.bounds[0]],
            "max": [round(float(v), 6) for v in scene.bounds[1]],
        },
        "units": "as authored in the source; GLB itself carries no unit declaration",
        "original_preserved": True,
        "warning": "Converted mesh is visual geometry only. Keep the original file and record the relationship in metadata.json (converted_file_format).",
    }
    if args.json:
        print(json.dumps(manifest, indent=2))
    else:
        print(f"converted {source.name} -> {output} ({manifest['output_bytes']} bytes, {triangles} triangles, {manifest['meshes']} mesh(es))")
        print("original file left untouched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
